# Создание бакета
resource "aws_s3_bucket" "example-bucket" {
  bucket        = "valetarbalet-lab5-tf-2026"
  force_destroy = true
  region        = "ru-msk"
}

# Создание объектов
resource "aws_s3_object" "object-one" {
  bucket = aws_s3_bucket.example-bucket.bucket
  region = "ru-msk"
  key    = "object-one"
  source = "docs/readme.md"
  acl    = "private"
  etag   = filemd5("docs/readme.md")
}

resource "aws_s3_object" "object-two" {
  bucket      = aws_s3_bucket.example-bucket.bucket
  region      = "ru-msk"
  key         = "tmp/object-two"
  source      = "docs/video.mp4"
  acl         = "private"
  source_hash = filemd5("docs/video.mp4")
}
