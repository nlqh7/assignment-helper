---
name: parse-assignment
description: 解析老师发的 Word 作业文档，提取全部要点，输出按区块划分的结构化 Markdown 文档。输入 .docx，输出可直接喂给 AI 的简洁提示词。
skill_type: user
---

# /parse-assignment

把老师发的长篇 Word 作业文档转化为结构化要点清单。同时提取文本和图片，多 Agent 并行分析，输出人看和 AI 看都合适的简洁文档。

## 执行流程

### Step 0 — 环境检查

检查 Python 环境和依赖：

```bash
python3 --version 2>&1 || python --version 2>&1 || echo "PYTHON_MISSING"
pip show python-docx Pillow 2>&1 || echo "DEPENDENCIES_MISSING"
```

如果缺少 Python 或依赖，提示用户安装：
```
需要 Python 3.10+ 和 python-docx、Pillow。
安装命令：
  pip install python-docx Pillow
```

### Step 1 — 提取文档内容

提取指定 .docx 文件的所有文本和嵌入图片：

```bash
python src/extract_docx.py "<用户提供的文件路径>" -o temp/extracted.json --image-dir temp/images
```

提取完成后，用 Read 工具读取 `temp/extracted.json`，也读取所有提取的图片（图片在 `temp/images/` 目录下）。

### Step 2 — 多 Agent 并行分析

使用 Workflow 工具启动多 Agent 分析。以下是 Workflow 脚本模板，将提取的文本内容和图片信息填入其中。

**重要**：分析时必须同时提供给 Agent 文本和图片，不能只分析文本。图片可能包含评分表截图、格式示例、流程图、二维码链接等关键信息。

```js
export const meta = {
  name: 'parse-assignment-doc',
  description: '多 Agent 并行分析作业文档，输出结构化要点',
  phases: [
    { title: 'Parallel Analysis' },
    { title: 'Synthesis' },
  ],
}

const EXTRACTED_TEXT = args.extractedText
const IMAGE_PATHS = args.imagePaths
const OUTPUT_TEMPLATE = args.outputTemplate

// ===== 阶段 1：三个 Agent 并行分析 =====
phase('Parallel Analysis')

const [formatResult, contentResult, submissionResult] = await parallel([
  () => agent(`
你是一位课程作业格式专家。

请阅读以下作业文档文本，同时查看提供的图片（如果有的话，图片中的格式示例、排版截图至关重要），提取所有与 **格式、字体、排版** 相关的要求。

提取内容包括但不限于：
- 字体要求（中文字体、英文字体、字号、加粗/倾斜）
- 行距、段前段后间距
- 页边距设置
- 标题格式（一级标题、二级标题的格式要求）
- 页眉页脚要求
- 封面要求
- 目录要求
- 字数限制
- 页面设置（A4、纸张方向等）

输出为 JSON：
{
  "formatRequirements": [
    {"item": "具体格式要求", "source": "文档原文描述", "isCritical": true/false}
  ],
  "wordCountLimit": "字数限制（如有）",
  "pageSetup": "页面设置要求",
  "hasImages": true/false,
  "imageInsights": "从图片中提取到的格式相关信息"
}

文档文本：
${EXTRACTED_TEXT}

图片：${IMAGE_PATHS.length > 0 ? IMAGE_PATHS.map(p => `\n- file:///${p}`).join('') : '（无图片）'}

请全面分析，不要遗漏任何格式要求。
`, { label: 'format-hunter', schema: null }),

  agent(`
你是一位大学课程设计评审专家。

请阅读以下作业文档文本，同时查看提供的图片（如果有流程图、架构图、示例图，图片中的信息可能很关键），提取所有与 **内容要求** 相关的信息。

提取内容包括但不限于：
- 任务目标是什么（一句话概述）
- 作业类型（论文/报告/程序设计/系统设计/实验报告等）
- 必须包含的章节/模块
- 每个章节的具体内容要求
- 要解决的问题/实现的功能清单
- 案例分析要求
- 文献引用要求
- 图表/代码片段要求
- 实验/测试要求
- 答辩/展示要求（如有）
- 参考资料/参考文献格式

输出为 JSON：
{
  "taskSummary": "一句话任务概述",
  "assignmentType": "作业类型",
  "sections": [
    {"name": "章节名称", "content": "该章节要写什么", "isRequired": true/false}
  ],
  "functionalRequirements": ["功能点1", "功能点2"],
  "referenceRequirements": "引用格式要求",
  "chartCodeRequirements": "图表/代码要求",
  "defenseRequirements": "答辩/展示要求（如有）",
  "hasImages": true/false,
  "imageInsights": "从图片中提取到的内容相关信息"
}

文档文本：
${EXTRACTED_TEXT}

图片：${IMAGE_PATHS.length > 0 ? IMAGE_PATHS.map(p => `\n- file:///${p}`).join('') : '（无图片）'}

请全面分析，不要遗漏任何内容要求。
`, { label: 'content-decomposer', schema: null }),

  agent(`
你是一位教学管理专家。

请阅读以下作业文档文本，同时查看提供的图片（评分表截图、提交说明截图等图片极可能包含关键信息），提取所有与 **提交要求、评分标准、截止日期** 相关的信息。

提取内容包括但不限于：
- 作业截止日期
- 提交方式（邮箱/在线平台/FTP等）
- 文件命名规则
- 打包格式要求（zip/rar/7z）
- 提交文件的完整清单
- 评分标准（每个评分项及分值）
- 评分权重分布
- 迟交/补交规则
- 查重/学术诚信要求
- 需要打印的纸质版要求
- 教师联系方式

输出为 JSON：
{
  "deadline": "截止日期和时间",
  "submissionMethod": "提交方式",
  "fileNameRule": "文件命名规则",
  "packagingFormat": "打包格式",
  "fileChecklist": ["必须提交的文件1", "文件2"],
  "gradingCriteria": [
    {"item": "评分项", "maxScore": 分值, "description": "评分说明"}
  ],
  "latePolicy": "迟交政策",
  "plagiarismCheck": "查重要求",
  "printRequirements": "纸质版要求",
  "contactInfo": "教师联系方式",
  "hasImages": true/false,
  "imageInsights": "从图片中提取到的提交/评分相关信息"
}

文档文本：
${EXTRACTED_TEXT}

图片：${IMAGE_PATHS.length > 0 ? IMAGE_PATHS.map(p => `\n- file:///${p}`).join('') : '（无图片）'}

请全面分析，不要遗漏任何提交和评分相关的信息。
`, { label: 'submission-grading', schema: null }),
])

// ===== 阶段 2：合成 =====
phase('Synthesis')

const synthesisPrompt = `
你是作业文档解析的合成专家。

现在有三份分析结果，分别来自：
1. **格式猎手** — 专注于格式/字体/排版要求
2. **内容拆解** — 专注于内容结构/章节/功能要求
3. **提交评分** — 专注于提交方式/截止日期/评分标准

请综合这三份结果，按以下 Markdown 模板生成最终文档。

规则：
- 去重：同一要点只保留一次
- 补漏：如果某个 Agent 遗漏了其他 Agent 发现的点，补充进去
- 精简：每一条用 1-2 句话说清楚，不要啰嗦
- 保留原文关键信息：具体要求中的数据（字号、日期、分值）不能丢掉
- 如果某个区块确实没有对应信息，标注「（文档未提及）」

## 输出模板 (严格按照这个格式):

# 📋 {作业名称} — 结构化要点

---

## 📌 任务概述
{一句话说清要做什么，什么类型}
{图片来源中发现的额外任务信息}

---

## 📐 格式与字体要求

| 项目 | 要求 |
|------|------|
| 字体 | ... |
| 字号 | ... |
| 行距 | ... |
| 页边距 | ... |
| 标题格式 | ... |
| 其他 | ... |

{如果图片中有格式示例，在这说明}

---

## 📝 内容要求

### 必须包含的章节/模块
1. **章节名** — 要写什么
2. ...

### 功能/实验要求
- 功能点 1
- ...

### 字数限制
...

### 参考文献要求
...

{如果图片中有流程图/架构图，在这说明图中内容}

---

## 📊 图表、代码与其他附加要求
{这一块列出图表、代码的特殊要求}

---

## 📦 最终提交要求

| 项目 | 说明 |
|------|------|
| 截止日期 | ... |
| 提交方式 | ... |
| 文件命名 | ... |
| 打包格式 | ... |

### 提交文件清单
- [ ] 文件 1
- [ ] 文件 2

---

## ⚠️ 评分标准

| 评分项 | 分值 | 说明 |
|--------|------|------|
| ... | XX分 | ... |

---

## 🤖 AI 提示词

以下是浓缩后的提示词，可直接喂给 AI 生成作业：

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

【评分要点】（生成时重点关注）
{精简列出}

请严格遵循上述所有要求，生成完整作业内容。
\`\`\`

---

## 🖼️ 文档中的图片说明
{列出所有提取到的图片及其包含的信息}

---

*由 /parse-assignment 自动生成 · {生成时间}*

---

请输出完整的 Markdown 文档，不需要额外解释。
`

const finalDoc = await agent(
  `
## 格式猎手（Agent A）的分析结果：
${formatResult || '（分析失败）'}

## 内容拆解（Agent B）的分析结果：
${contentResult || '（分析失败）'}

## 提交评分（Agent C）的分析结果：
${submissionResult || '（分析失败）'}

请按模板合成最终文档：
${synthesisPrompt}
`,
  { label: 'synthesizer' }
)

return finalDoc
```

### Step 3 — 保存输出

将 Workflow 返回的最终 Markdown 内容写入文件：

```bash
# 生成输出文件名：原文件名_结构化.md
# 提取原文件名（不含扩展名），加上 _结构化.md 后缀，写入 output/ 目录
```

保存到 `output/{原文件名}_结构化.md`。

### Step 4 — 清理

删除 `temp/` 下的临时文件和图片：
```bash
rm -rf temp/images/ temp/extracted.json
```

### Step 5 — 向用户报告

输出最终文档路径，提示用户：
1. 最终 Markdown 已生成在 `output/` 下
2. 文件末尾的「🤖 AI 提示词」区块可以直接复制喂给 AI
3. 如果某个区块信息不完整，可能是原文档本身就没有对应内容

## 注意事项

- 如果用户没有提供文件路径，先询问
- 如果提取出的图片很多（>10 张），只让 Agent 重点查看前 10 张，剩余的按文件名跳过；但提取阶段必须全部提取
- 合成阶段如果三个 Agent 的结果互相矛盾，以内容拆解的判断为准（内容通常最权威）
- 生成时间使用北京时间 (UTC+8)
- 所有 Agent 调用默认不需要 schema，让它们自由输出文本，由合成 Agent 统一格式化
