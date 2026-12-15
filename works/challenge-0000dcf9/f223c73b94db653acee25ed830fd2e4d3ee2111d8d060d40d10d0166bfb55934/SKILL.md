---
name: local-edit-version-guard
description: 面向科研插图局部修改与连续版本保护的 Skill。每轮从指定底图版本出发，只改目标对象（颜色/材质/形状/素材替换），保护其余区域，并保留此前已确认的修改。适用于 /input/case.json 的成图任务，产出图片、修改前后对照、修改记录与 /app/output/result.json。不处理成组文字与语言版本排版（G04），不虚构原图不存在的实验细节。
---

# G03 局部修改与连续版本保护

## 1. 适用与不适用

适用：医学/生物/化学/材料等科研插图（示意图、组织切片标注图、腔体与器械示意、装置剖视图等）中，对单个或少量对象做大改 颜色、材质、形状、素材替换，且要求其余像素尽量不变；并在多轮修改之间保持版本一致性。
不适用：整图重绘、风格迁移、成组文字与多语言排版（归 G04）、需要补出原图未含实验细节的“还原”。

## 2. 输入契约

运行时读取 `/input/case.json` 与 `/input/task.md`。样例字段（缺失字段按第 6 节处理）：

```json
{
  "case_id": "g03-xxx",
  "base_image": "/input/fig_base.png",
  "base_version": "v2",
  "round": 3,
  "target": {"id": "kidney_left", "bbox": [410, 260, 190, 150],
              "prompt": "把左肾改为深红色哑光材质，保持轮廓与位置"},
  "protect": [{"id": "vessels", "bbox": [380, 300, 300, 120]},
               {"id": "labels", "bbox": [10, 10, 1024, 60]}],
  "asset": {"path": "/input/asset.png", "scale": 0.5, "anchor": "center"},
  "versions_dir": "/app/work/versions",
  "output_contract": {"required_fields": ["case_id", "status", "images", "records"]}
}
```

每轮输入必须给出：底图版本、改哪里、怎么改、哪些区域不能动。若同一 case 有多轮，按 round 递增顺序执行，round n 的底图 = round n-1 的输出（除非 case 显式指定其他 base_version）。

## 3. 目录与产物

- 版本台账：`/app/work/versions/ledger.json`，记录每轮 base、目标、保护、对齐参数、输出文件名、校验摘要。
- 单轮产物：`/app/work/versions/v{n}/image.png`（该轮最终图）、`before.png`、`mask_target.png`、`mask_protect.png`、`align.json`。
- 交付：对照图 `/app/output/compare.png`（左原有右新版或上下拼接）、说明 `/app/output/record.md`、元数据 `/app/output/result.json`。

`mask_*.png`、`before.png` 属于过程证据，可与最终图一起提交，不替代 result.json。

## 4. 主流程（每轮执行一次）

1. **锁定底图**。按第 5 节选择版本，解码并记录像素宽高 W、H 和 SHA256。台账与实际哈希不一致时停止该轮，记录冲突。
2. **掩膜与对齐**。按输入坐标约定换算为左上角原点的像素。若给出 [x,y,w,h]，用 [floor(x),ceil(x+w)) 和 [floor(y),ceil(y+h))，裁到图内。非正尺寸或空集须复核。框内沿可见轮廓取目标掩膜 T，保护对象、标签及已确认的非本轮改动合并为 P，只允许在 M=T 减 P 内修改。
   素材原尺寸为 a×b，按约定比例 s 等比缩放至 round(a×s)×round(b×s)。中心对齐时用目标中心减去缩放后半宽、半高求左上角。其他锚点按相同相对位置对齐。将坐标、缩放、交集面积和掩膜路径记入 `align.json`。
3. **冲突裁决**。若 M 为空或面积不足 T 的 15%，记录 needs_review 并暂停该目标，不得扩大授权区域。
4. **调用生图模型**：只提交“底图 + 目标框裁片 + prompt + 素材”，要求返回与裁片同尺寸的局部结果；强调只改裁片内部。素材替换时按 `align.json` 的放置框缩放合成，不整体重绘。
5. **回贴与保护校验**。将裁片按原坐标对齐，在 M 内按透明度合成，羽化仅限内侧。M 外逐像素复制底图。保存无损图再解码，对齐色彩空间后统计 M 外及 P 内变化像素数与最大通道差。任一差异均回退并重查。检查目标是否实际改变、边缘有无接缝。
6. **产物落盘与台账**：写入 `v{n}/` 系列文件，追加 ledger：`{round, base_version, output_version:"v{n}", target_id, protect_ids, align_sha, protect_fallback_count}`。
7. **交付**。将已核对的目标版本无损复制为 `/app/output/final.png`，以相同尺度拼接前后图，记录每轮底图、目标、保护和回退。按实际 output_contract 写 result.json。以下仅示意字段。

```json
{
  "case_id": "<case_id>",
  "status": "ok",
  "images": {"final": "/app/output/final.png", "compare": "/app/output/compare.png"},
  "records": [{"round": 1, "base_version": "v0", "output_version": "v1", "target_id": "kidney_left", "protect_fallback_count": 0}]
}
```

`status` 取值：`ok` / `partial`（有 needs_review 或保护回退）/ `failed`（底图缺失或不可解码）。数值字段只写实际计算值。

## 5. 判断规则

- 显式指定版本优先。未指定则按该案例连续台账取上次确认版，不用同名文件猜测。若有冲突，保留已确认版本，标记 partial。
- 同一对象同时指定修改和保护时，仅在明确允许的属性和范围内修改，否则标记 needs_review。
- 先核对 scale 的单位基准，按原图坐标一次定位并从原素材缩放，避免反复插值。
- 颜色/材质修改：prompt 只描述目标可见属性，不写“重画整张图”。
- 形状变化若需超出原轮廓，仅使用明确授权的扩展区，仍须扣除 P。
- 单位与标注：只改颜色/材质时不动图中标尺、色标与文字像素。

## 6. 失败处理

- `case.json` 缺 `base_image`：从 `versions_dir` 找最新 output_version；再缺则 `status=failed`，不出假图。
- 缺框时按描述定位可辨认轮廓，保护其余区域。无法确定目标或保护边界时暂停该目标，标 partial。
- 生图返回尺寸不符：用最近邻缩放到裁片尺寸，记录实际缩放比；连续两次不符则退化为按 `align.json` 用素材直接合成并把 `status` 置 `partial`。
- 保护回退后目标效果受损：保留回退，`status=partial`，在 record 写明“保护优先”。
- 超过 64 次模型请求或 900 秒：停止新请求，用已有轮次产物完成 record 与 result.json，`status=partial` 并注明未完成轮次。

## 7. 复核清单（每轮结束自检）

- [ ] 底图版本来自显式指定或台账，SHA 前 12 位已记录。
- [ ] 逐项核对目标属性，M 外与保护区和底图完全一致。
- [ ] 素材缩放基准和锚点已记录。
- [ ] 台账含本轮记录，result.json 含 case 的必填字段且 JSON 闭合。
- [ ] record.md 只写实际执行的步骤，不写未做的检查。

## 8. 复用

新案例替换输入和图稿，独立建立台账。多对象按授权顺序处理，每次都用上一对象的确认结果作底图，并复核其余对象。没有图像处理或核验能力时说明缺项，禁止伪造图像、像素差及哈希。
