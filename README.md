# Nanopublication 科研阅读 Skill — 使用与方法说明

公开仓库：<https://github.com/mizu191/nanopublication-skill>。当前版本 v1.2，采用 MIT License。示例为合成示意，不是任何平台的正式案例答案。

公开仓库：<https://github.com/mizu191/nanopublication-skill>。当前版本 v1.1，采用 MIT License。示例为合成示意，不是任何平台的正式案例答案。

## 1. 这是什么

一个可被 Agent 调用的科研阅读 Skill。它把“读论文、答问题”变成可复核的知识单元：论文段落被拆成**一条条可独立判断真假的原子断言**，每条断言绑定**最小充分证据片段**与**原文位置（页码/段落/图表/公式/字段）**，并记录**论文-作者-年份-版本-DOI** 来源元数据，最终输出可被程序直接解析的 `result.json`。

面向四个质量目标（对应课题关注点）：

| 目标 | 含义 | 落点 |
|-|-|-|
| 拆得细 | 一段结论拆成单条可判定真假的断言 | §4 断言拆分规则 |
| 对得上 | 每条断言绑定最小充分证据 + 原文位置 | §5 证据绑定规则 |
| 追得回 | 断言→证据→论文→作者→年份→版本链路完整 | §6 来源元数据 |
| 读得懂 | 字段约定 + 序列化形态可直接解析 | §7/§9 输出契约 |

## 2. 文件结构

```
SKILL.md                      主 Skill：触发条件、工作流、规则、输出契约
resources/schema.json         字段字典 + JSON Schema（唯一权威）
resources/predicates.json     关系类型受控词表
resources/entity_types.json   主体/客体类型受控词表
resources/evidence_types.json 证据类型受控词表
resources/quality_checks.md   质量检查规则（可复现判定依据，含去重合并）
resources/assertion_examples.md 20 条断言拆分/去重示范（可复用）
resources/question_set.md     6 类高频任务模板（可复用题集）
scripts/index_pdf.py          逐页/页内段落索引、源文件哈希与页数（标准库 + Poppler）
scripts/validate_np.py        结构/契约/引文定位校验与机械定位注解（标准库）
scripts/export_trig.py        四图 Nanopublication TriG 导出（标准库）
examples/example_task.md      最小调用示例：输入
examples/example_result.json  最小调用示例：示意输出（标注为示例）
```

## 3. 完整调用步骤

1. 平台把 Skill 安装到 `/skills/weekly-skill`，加载后 Agent 获得上述规则与词表。
2. 执行期读 `/input/case.json`（含 `case_id`、可能的 `output_contract`）与 `/input/task.md`（任务要求）。**案例自带字段契约优先，禁止用默认 schema 覆盖或改名。**
3. 按 SKILL.md §3 工作流：识别边界 → 取全文（PDF 文本提取 / 无文本层则 OCR）→ 定位片段 → 拆分断言 → 绑定证据 → 补来源 → 质量检查。
4. 写 `/app/output/result.json`，必须含 `case_id` 与全部原输出契约字段。
5. 建页/段落索引：`python /skills/weekly-skill/scripts/index_pdf.py /input/论文.pdf --source-id S1 --out /app/work/pages.jsonl --manifest /app/work/source-manifest.json`；无文本层会失败并提示 OCR。
6. 结构/契约自检：`python /skills/weekly-skill/scripts/validate_np.py /app/output/result.json --case /input/case.json`；有页文本时加 `--pages /app/work/pages.jsonl --annotate` 核验引文并写入实际页码、规范化偏移和引文哈希。0 个错误才可交付。
7. 任务允许附加产物时，可运行 `python /skills/weekly-skill/scripts/export_trig.py /app/output/result.json /app/output/nanopublications.trig` 导出四图结构；不声称签名或网络发布，也不要把静态 `.trig` 放进 Skill 资源包。

## 4. 输入输出解释

- **输入**：`case.json`（案例标识与材料）、`task.md`（任务）、论文 PDF/文本。
- **输出**：`result.json`，顶层字段 `case_id / input_identity / status / status_reason / result(assertions) / evidence_and_boundaries / sources / uncertainty / changes / created_at / produced_by`。
- **每条断言**：`id / text / subject / predicate / object / conditions / scope / negation / evidence / provenance / confidence / checks`。字段定义见 `resources/schema.json`。
- **未报告/无法判断/冲突**：分别写入 `evidence_and_boundaries.unreported / uncertain / conflicts`，不写成事实。

## 5. 关键方法

- **断言拆分**：单一主语+关系+宾语；拆分并列与因果链；保留条件、数值、单位；保持关系方向。
- **证据最小充分性**：`quoted_text` 逐字引用最短支撑片段；无法支撑则 `null` + 降置信度 + 列入 uncertain。
- **受控词表**：关系、主体类型、证据类型均来自 `resources/*.json`，保证可解析与可比较。
- **质量检查**：过宽、证据不足、关系方向错误、主体混淆、来源缺失五类，判定标准见 `resources/quality_checks.md`。

## 6. 适用场景与限制

- 适用：有文本层的论文 PDF、网页全文、摘要；阅读题、论文解析、问答、提取、翻译、核验、知识结构化。
- 限制：不自行解析二进制 PDF（依赖平台文本提取/OCR 工具）；不判定“科学是否正确”，只判定“断言是否忠实原文、证据是否支撑、链路是否完整”；OCR 场景置信度降级、位置退化为页面级。

## 7. 失败处理与自查

- 扫描版无文本层 → OCR + 记录不确定性；原文无法访问 → `status=partial/refused` + 原因；断言找不到支撑 → `confidence=low` + `quoted_text=null`；断言与证据冲突 → 写 `conflicts`；字段缺失 → `null` + 列入 `unreported`。
- 自查：先跑 `scripts/validate_np.py`；再抽查 1 条断言能否按 `evidence.location` 回到原文；核对 `predicate` 方向与原文一致。

## 8. 形式规范参考

TriG 导出采用 assertion、provenance、publication info 与 Head 四图结构；本仓库只生成本地未签名文件，不生成 Trusty URI，也不声称已发布到 Nanopublication 网络。结构定义见 [Nanopublication Guidelines](https://nanopub.net/docs/guidelines)。

## 8. 形式规范参考

TriG 导出采用 assertion、provenance、publication info 与 Head 四图结构；本仓库只生成本地未签名文件，不生成 Trusty URI，也不声称已发布到 Nanopublication 网络。结构定义见 [Nanopublication Guidelines](https://nanopub.net/docs/guidelines)。
