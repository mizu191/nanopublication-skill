---
name: nanopublication
description: 科研论文/文献阅读与知识结构化工具。任务涉及论文阅读、解析、结论提取、断言拆分、证据核验、来源检索、翻译问答或知识结构化，且要求“回答问题也给出依据”时使用。把结论拆成可独立判断真假的原子断言（Nanopublication），为每条断言绑定逐字的最小充分证据和页码/段落/图表/公式定位，记录来源与不确定性，输出严格服从案例 output_contract 的可解析 JSON。适用于阅读题、论文解析、问答、提取、翻译、核验；不用于与文献无关的纯计算、纯绘图或纯代码调试。
---

# Nanopublication 科研阅读 Skill

目标：把“读论文、答问题”变成可复核的知识单元——**拆得细、对得上、追得回、读得懂**。本 Skill 只判断“断言是否忠实材料、证据是否支撑、链路是否完整”，不替论文作者证明科学命题为真。

## 1. 使用边界

使用：有论文 PDF/文本/网页/摘要，任务要求阅读、解析、翻译、问答、提取、核验或知识结构化并给出依据。
不使用：任务与文献无关，或明确要求只给最终数值、不要来源。

## 2. 输入与路径（先读实际文件）

- `/input/case.json`：至少含 `case_id`，可能含材料路径、字段约束和 `output_contract`。
- `/input/task.md`：本次任务要求。
- 论文材料：以 `/input` 下实际文件为准；不得根据文件名或领域标签猜内容。
- 工作目录 `/app/work`；最终结果写 `/app/output/result.json`。
- 本 Skill 安装目录为 `/skills/weekly-skill`。**从该绝对路径读取脚本与词表**，不要假设当前目录是 Skill 根目录。

### 契约优先级（不可违反）

1. `case.json` / `task.md` 明示的 `output_contract`、字段名、层级与格式优先。
2. 原样保留全部约定字段，尤其 `case_id`；不得改名、删除或把必填字段额外套进自建层级。
3. 仅当案例未规定结构时，使用 §9 的默认结构与 `resources/schema.json`。若案例规定不同键名，把断言、证据、来源映射到其指定键；不得因套用默认 schema 而漏掉原字段。
4. 仅当案例明确允许附加字段/产物时，才添加 `verification`、文件哈希或 `nanopublications.trig`；它们不能替代 `result.json`，也不得影响原契约字段。

## 3. 八步工作流

1. **列边界**：复述要回答的问题、材料清单、输出字段与排除范围；先保存含全部必填字段的诚实骨架，标注未完成项。
2. **取全文**：先按 `case.json` 的材料路径找到实际文件，用 PDF 文本工具提取并保留页分隔；无文本层走 OCR。不得把示例路径当作真实文件名。可选索引器仅在确有帮助时运行：`python /skills/weekly-skill/scripts/index_pdf.py <case.json中的实际文件路径> --source-id S1 --out /app/work/pages.jsonl --manifest /app/work/source-manifest.json`。索引失败不阻断主任务，记录原因后直接阅读已提取文本。
3. **建覆盖清单**：按任务列出必须覆盖的结论/实体/数值/问题子项；扫描摘要、结果、讨论、图表标题和表注，不只读摘要。
4. **拆断言**：按 §4 拆成原子断言，保留条件、比较基准、数值与不确定性措辞。
5. **绑证据**：按 §5 逐字引用最小充分片段并定位；间接推论写明推理链。
6. **补来源**：只记录实际材料中可见的标题、作者、年份、DOI、版本与路径；未知填 `null`。
7. **质量门禁**：执行 §7；先修正再导出。无法用脚本判定的语义检查须人工逐条完成，不得把所有 `checks` 机械设为 `true`。
8. **导出**：按案例契约写 UTF-8 JSON（禁止 Markdown 代码围栏、NaN、注释和尾逗号），运行校验，必要时保存部分结果及原因。

**主任务优先**：可选索引、机械注解、RDF 导出均不得挤占核心阅读与复核。每种可选工具最多尝试一次；失败即记录并回退，不反复调试。任何情况下先交付完整、诚实的 `result.json`，再考虑附加产物。

## 4. 拆得细：原子断言规则

一条断言只表达一个可独立判真假的科研主张，尽量形成一个主语—关系—宾语结构。

- 拆并列：`A 和 B 均升高` → `A 升高`、`B 升高`。
- 拆因果链：`X 导致 Y，从而 Z` → `X 导致 Y`、`Y 导致 Z`；两段各自有证据才可都收。
- 条件不丢：`conditions` 保留温度、剂量、时间、样本、对照、模型、统计阈值；`scope` 保留体外/体内、物种、数据集与时间范围。
- 数值不丢：均值、效应量、单位、误差、样本量、显著性按原文保留；倍数变化与百分点变化不可混写。
- 方向不改：升/降、促进/抑制、正/负相关、主动/被动与处理组/对照组方向必须和原文一致。
- 强度不改：`提示/可能/相关` 不改成 `证实/必然/因果`；`不显著` 不等于 `证明无效`。
- 引文观点与作者结论分开：若原文只是转述他人研究，主体标为该被引研究，不冒充本文实验结果。
- 不编造：原文没有的数值、机制、作者、DOI 不补；未报告就明确写未报告。
- 映射关系词：把中文措辞按 `predicates.json` 的 `zh`/`synonyms` 映射到规范 `predicate`，方向必须一致。被动句（如“Y 被 X 抑制”）主语是 Y；若用 `inhibits`，主语必须是 X，否则换方向词或改写主体，不得把“被抑制”写成“促进”。
- 映射主体类型：把中文实体按 `entity_types.json` 的 `zh` 归入规范 `type`；拿不准用 `other`，不要为填表而误归类。

## 5. 对得上：证据绑定与逐字核验

- `evidence.quoted_text` 是**逐字复制**的最小充分片段，不得翻译、润色、拼合两个不相邻句子或改动数字。
- **可定位必检**：只要已获得页文本，`quoted_text` 就必须能在声明页文本中定位（允许空白/Unicode 规范化）。找不到就修正引文，或按“找不到支撑片段”处理；禁止保留一个无法回原文的引用。此检查是轻量的，不依赖索引脚本。
- `evidence.location` 至少给 `source_id` 对应来源与 `page`；`paragraph` 明确定义为**该页内从 1 起的段落序号**，同时给稳定 `paragraph_id`（如 `S1:p3:para2`）。有则补 `section`、`figure/table/equation`。跨页证据使用多个证据对象或明确页范围，不伪造单页引文。
- `evidence_type`：`direct_quote` / `numerical_result` / `figure` / `table` / `equation` / `indirect_inference`。
- 间接推论在 `minimality_note` 写出推理链，`confidence.level` 不得为 `high`。
- 找到多个候选片段时，选足以支撑主体、关系方向、条件与数值的最短者；删掉任何必需条件都不算最小充分。
- 找不到支撑：`quoted_text=null`、`confidence.level=low`、`checks.evidence_aligned_ok=false`、`issues` 说明原因，并列入 `uncertain`；禁止编造引用。
- 冲突：保留相互冲突的原文与位置，写入 `conflicts`，不擅自裁决为事实。
- OCR/跨栏文本异常：用规范化匹配核对，但展示引文尽量恢复原排版；注明 OCR 与定位局限。

### 可选机械核验

页文本存在、且案例契约允许附加 `verification` 字段时才运行：

```sh
python /skills/weekly-skill/scripts/validate_np.py /app/output/result.json --pages /app/work/pages.jsonl --annotate
```

脚本会检查规范化后的引文是否出现在声明页。全部检查通过且使用 `--annotate` 时，回写匹配页、规范化字符区间和引文 SHA-256；这些只证明“字符串可定位”，`semantic_support` 保持 `not_assessed`，语义支撑仍需逐条人工检查。匹配失败必须回原文修正，不得只删校验步骤。

## 6. 追得回：来源与 Nanopublication 层次

每条断言的 `provenance.source_id` 必须能解析到 `sources[]`；`sources[]` 至少记录实际文件名/URL。将索引 manifest 中真实的 `sha256`、`page_count`、`text_extraction` 合入对应来源，便于版本复核。论文标题、作者、年份、期刊、DOI、版本可从材料确认则填，否则 `null`。来源链为：断言 → 证据位置/稳定段落 ID → 来源条目与文件哈希 → 实际文件。

语义上区分三层：**assertion**（科学主张）、**provenance**（主张来自哪篇论文/哪段证据）、**publication info**（本次结构化结果的创建时间、创建者与版本）。不得把 Skill 创建者写成原论文作者。

仅当任务明确要求 RDF/TriG 或额外机器可读导出时才运行；一般阅读问答不要生成：

```sh
python /skills/weekly-skill/scripts/export_trig.py /app/output/result.json /app/output/nanopublications.trig
```

导出遵循四图结构：Head 连接 assertion、provenance、publication info。该文件是本地结构化导出，**不声称已签名、发布或具有 Trusty URI**。

## 7. 质量门禁

1. **完成度**：逐一对照任务与覆盖清单；答案非空、所有子问题有结论或明确的未报告/无法判断。`summary` 中的每个实质性主张都必须能在断言列表中找到对应项，不得在摘要里新增无证据的因果、数值或推广结论。
2. **契约**：`case_id` 一致；原 `output_contract` 字段无缺失、无改名；JSON 可解析。
3. **粒度**：无一条断言塞多个独立关系；并列/因果已拆。
4. **证据**：引文逐字且最小充分；主体、方向、条件、数值与断言一致；间接推论不标高置信度。
5. **主体与关系**：无处理组/对照组、作者实验/他人文献混淆；`predicate` 在词表内且方向正确。
6. **来源**：`source_id` 可解析；元数据真实；未确认字段为 `null`。
7. **去重**：同主体+同关系+同宾语+同条件+同数值合并，保留最完整出处；条件不同不得误并。
8. **状态诚实**：完整可核验才 `success`；有缺口用 `partial` 并写明缺口；材料不足用 `cannot_judge`；失败写 `failed` 与可接管位置。

结构自检：

```sh
python /skills/weekly-skill/scripts/validate_np.py /app/output/result.json --case /input/case.json
```

`checks` 字段是人工/脚本检查的结果，不是装饰；发现问题必须写入 `issues`，不得为了通过形式检查而虚假置真。

## 8. 异常处置

| 情况 | 处置 |
|-|-|
| 扫描版无文本层 | OCR；`sources[].notes` 标注 OCR；置信度降级；页级定位 |
| 原文不可访问/缺材料 | `partial` 或 `cannot_judge`，说明缺什么；不从标签补造 |
| 证据在图/表/公式 | 填编号与页码，必要时给渲染预览；不能看清就写不确定 |
| 跨页/跨栏/跨图表 | 分证据对象记录；引文不拼接；说明定位 |
| 找不到支撑 | 低置信度、空引文、列入 `uncertain` |
| 断言与证据冲突 | 写 `conflicts`，不输出为事实 |
| 字段无数据 | `null` + `unreported`；不用 0/空串冒充 |
| 工具失败/预算不足 | 先保留部分 result.json；写 `failed/partial`、原因与已完成范围 |

## 9. 默认 result.json（仅在案例未另定时使用）

完整字段字典：`/skills/weekly-skill/resources/schema.json`。

```json
{
  "case_id": "取自 case.json",
  "input_identity": {"case_id": "...", "task_summary": "...", "materials": []},
  "status": "success | partial | cannot_judge | refused | failed",
  "status_reason": "状态原因与限制",
  "result": {"summary": "直接回答", "assertions": [], "structured_fields": {}},
  "evidence_and_boundaries": {"locations": [], "unreported": [], "uncertain": [], "conflicts": []},
  "sources": [{"source_id": "S1", "filename": "...", "paper_title": null, "authors": [], "year": null, "journal": null, "doi": null, "version": null, "access_path": null, "notes": null}],
  "uncertainty": [],
  "changes": [],
  "created_at": "ISO8601",
  "produced_by": "nanopublication-skill v1.4"
}
```

每条断言包含 `id / text / subject / predicate / object / conditions / scope / negation / evidence / provenance / confidence / checks`。`evidence` 至少含 `quoted_text / location / evidence_type`，可附 `verification` 记录匹配方式与页内偏移。

## 10. 示例、复用与限制

- 最小输入/示意输出：`/skills/weekly-skill/examples/example_task.md`、`example_result.json`；它们是**合成示例，不是正式案例结果**。
- 20 条拆分与去重示范：`resources/assertion_examples.md`；6 类任务模板：`resources/question_set.md`。
- 校验器、文档索引器和 TriG 导出器仅用 Python 标准库；PDF 文本提取使用预装 Poppler `pdftotext`，无文本层时使用平台 OCR。
- 版本 v1.4；公开仓库链接见提交目录根 `GITHUB_URL.txt`。
