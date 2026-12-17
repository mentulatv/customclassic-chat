# Korean text recognition

`korean_rec.onnx` and `korean_dict.txt` are PaddleOCR's Korean PP-OCRv5 mobile recogniser (Apache License 2.0),
as RapidOCR publishes it:

- https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/rec/korean_PP-OCRv5_rec_mobile.onnx
  (SHA-256 cd6e2ea50f6943ca7271eb8c56a877a5a90720b7047fe9c41a2e541a25773c9b)
- https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/paddle/PP-OCRv5/rec/korean_PP-OCRv5_rec_mobile/ppocrv5_korean_dict.txt

The main recogniser reads Latin, Chinese and Japanese but not Hangul; a line that looks like it held Korean is
read again with this one (reader.py, `Reader._korean`). It's loaded the first time that happens.
