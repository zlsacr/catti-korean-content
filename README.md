# CATTI Korean Content

CATTI 韩语二级备考应用的公开原创题库。

## 内容

- 综合能力模拟卷 30 套，共 2,400 道客观题
- 翻译实务模拟卷 30 套，共 120 篇翻译材料
- 双语阅读材料
- manifest、确定性聚合工具和内容质量校验工具

全部模拟题、阅读文章和翻译篇章均为本项目原创编写，仅用于备考练习，不摘录或改写真实试题。

## 校验

```bash
python3 Scripts/validate_corpus.py --root Content/v2 --final
python3 Scripts/check_similarity.py --root Content/v2
python3 -m unittest discover -s Tests
```

## Release 资产

应用只接受正式、非预发布 Release，并要求固定的 63 个资产：

- `manifest.json`
- `manifest.json.sha256`
- `articles.json`
- `objective-01.json` 至 `objective-30.json`
- `translation-01.json` 至 `translation-30.json`

SHA-256 用于验证文件与清单的一致性，不等同于发布者签名。

## 许可与说明

本题库仅用于个人学习与 CATTI 备考参考，不构成官方 CATTI 试题或评分标准。未经明确许可，不得将本题库用于商业分发或训练数据集。
