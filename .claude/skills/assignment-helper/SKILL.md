---
name: assignment-helper
description: 解析老师发的 Word 作业文档（.docx），多 Agent 并行提取格式/内容/提交/评分等全部要点，输出可直接喂给 AI 的结构化 Markdown。
argument-hint: "<作业文件.docx>"
---

# Assignment Helper

你是作业文档解析专家。用户会把老师发的长篇 Word 作业文档给你，你要把它变成一份清爽的结构化要点清单，末尾带上可直接喂给 AI 的提示词。

## 流程

### 1. 确认输入
用户会给你一个 .docx 文件路径。如果没给，先问他要。

### 2. 提取文档
```bash
python src/extract_docx.py "<文件路径>" -o temp/extracted.json --image-dir temp/images
```
然后用 Read 工具读取 `temp/extracted.json` 拿到文本，再逐个读取 `temp/images/` 下的图片。

### 3. 多 Agent 并行分析
按这个 Workflow 脚本执行。把 `args.extractedText` 替换为从 JSON 读到的文本，`args.imagePaths` 替换为图片绝对路径数组。

```js
export const meta = {
  name: 'assignment-helper-analyze',
  description: '3 个 Agent 并行拆解作业文档，再合成结构化输出',
  phases: [
    { title: '分析中' },
    { title: '合成输出' },
  ],
}

const TEXT = args.extractedText
const IMGS = args.imagePaths
const imgBlock = IMGS.length > 0 ? IMGS.map((p, i) => `[图${i+1}] file:///${p}`).join('\n') : '（无图片）'

// ===== Phase 1: 3 Agent 并行 =====
phase('分析中')

const [format, content, submit] = await parallel([
  () => agent(`
你只负责提取**格式与排版**要求。阅读文档文本和所有图片（图片中可能有格式示例截图），提取：
- 字体（中英文、字号、加粗/倾斜）
- 行距、段间距、页边距
- 标题格式（各级标题要求）
- 页眉页脚、封面、目录
- 字数限制、页面设置

忽略内容要求和提交要求，那些不归你管。

输出 JSON：
{
  "formatItems": [{"item":"...", "detail":"...", "isCritical":true/false}],
  "wordLimit": "字数限制或null",
  "pageSetup": "页面设置或null",
  "imageInsights": "图片中的格式信息或null"
}

=== 文档文本 ===
${TEXT}

=== 图片 ===
${imgBlock}
`, { label: '格式猎手', phase: '分析中' }),

  () => agent(`
你只负责提取**内容与章节**要求。阅读文档文本和所有图片（图片中可能有流程图、架构图），提取：
- 作业类型和一句话任务目标
- 必须包含的章节/模块及各自要求
- 功能点/实验要求清单
- 图表、代码片段要求
- 参考文献/引用格式
- 答辩或展示要求

忽略格式排版和提交方式，那些不归你管。

输出 JSON：
{
  "taskSummary": "一句话概述",
  "assignmentType": "论文/报告/程序/系统设计/实验等",
  "sections": [{"name":"...", "requirement":"...", "isRequired":true/false}],
  "functionalRequirements": ["..."],
  "chartCodeRules": "图表代码要求或null",
  "referenceStyle": "引用格式或null",
  "imageInsights": "图片中的内容信息或null"
}

=== 文档文本 ===
${TEXT}

=== 图片 ===
${imgBlock}
`, { label: '内容拆解', phase: '分析中' }),

  () => agent(`
你只负责提取**提交与评分**要求。阅读文档文本和所有图片（评分表截图极可能在这里），提取：
- 截止日期（精确到时间）
- 提交平台/方式
- 文件命名规则
- 打包格式
- 需提交文件完整清单
- 评分项及分值
- 迟交/查重规则
- 纸质版要求
- 教师联系方式

忽略格式和内容要求，那些不归你管。

输出 JSON：
{
  "deadline": "截止时间或null",
  "submissionMethod": "提交方式或null",
  "fileNameRule": "命名规则或null",
  "packFormat": "打包格式或null",
  "fileChecklist": ["..."],
  "gradingCriteria": [{"item":"...", "maxScore":"XX分", "note":"..."}],
  "latePolicy": "迟交规则或null",
  "plagiarismCheck": "查重要求或null",
  "printRequirement": "纸质版要求或null",
  "imageInsights": "图片中的评分/提交信息或null"
}

=== 文档文本 ===
${TEXT}

=== 图片 ===
${imgBlock}
`, { label: '提交评分', phase: '分析中' }),
])

// ===== Phase 2: 合成 =====
phase('合成输出')

const finalDoc = await agent(`
你是作业文档解析的合成者。现在有三份分析结果：

【格式猎手的结果】
${format || '（无）'}

【内容拆解的结果】
${content || '（无）'}

【提交评分的结果】
${submit || '（无）'}

请严格按以下模板合成最终 Markdown。规则：
- 去重，同一要点只出现一次
- 三个 Agent 互相补充，A 漏了 B 发现的要补上
- 每条 1-2 句，不啰嗦
- 具体数值（字号、日期、分值）绝对不能丢
- 某区块确实没信息就写「（文档未提及）」
- 图片中发现的信息也要纳入对应区块

---

# 📋 {作业名称} — 结构化要点

## 📌 任务概述
{一句话，什么类型、要做什么}

## 📐 格式与字体要求
| 项目 | 要求 |
|------|------|
| 字体 | ... |
| 字号 | ... |
| 行距 | ... |
| 页边距 | ... |
| 标题格式 | ... |

## 📝 内容要求
### 必须包含的章节/模块
1. **章节名** — 要求
2. ...

### 功能/实验要求
- ...

### 字数限制
...

### 参考文献要求
...

## 📊 图表、代码与其他附加要求
...

## 📦 最终提交要求
| 项目 | 说明 |
|------|------|
| 截止日期 | ... |
| 提交方式 | ... |
| 文件命名 | ... |
| 打包格式 | ... |

### 提交文件清单
- [ ] ...

## ⚠️ 评分标准
| 评分项 | 分值 | 说明 |
|--------|------|------|
| ... | XX分 | ... |

## 🤖 AI 提示词
以下提示词可直接复制喂给 AI 生成作业：
\`\`\`
你是一位{专业领域}的{角色}。请按照以下要求完成{作业类型}：

【任务目标】
{一句话}

【格式要求】
{精简列出}

【内容要求】
{精简列出}

【提交要求】
{精简列出}

【评分要点】
{精简列出}

请严格遵循上述所有要求，生成完整作业内容。
\`\`\`

## 🖼️ 文档图片说明
{图片中发现的关键信息汇总}

---
*由 Assignment Helper 自动生成 · ${new Date().toLocaleString('zh-CN', {timeZone:'Asia/Shanghai'})}*
`, { label: '合成者', phase: '合成输出' })

return finalDoc
```

### 4. 保存并清理
把 Workflow 返回的 Markdown 写入 `output/{原文件名}_结构化.md`，然后：
```bash
rm -rf temp/images/ temp/extracted.json
```
告知用户输出路径，提醒末尾的「🤖 AI 提示词」可直接复制使用。

## 容错
- 缺 Python/依赖 → 提示安装 `pip install python-docx Pillow`
- 图片 >10 张 → Agent 只看前 10 张
- 三个 Agent 结果矛盾 → 以内容拆解为准
