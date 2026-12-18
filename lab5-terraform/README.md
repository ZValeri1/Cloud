# Лабораторная работа 5. Инфраструктура как код (Terraform + S3)

Terraform-скрипт, который создаёт бакет в VK Cloud Object Storage и загружает в него файлы:

- `docs/readme.md` → объект `object-one`
- `docs/video.mp4` → объект `tmp/object-two`

## Файлы

| Файл | Назначение |
|---|---|
| `provider.tf` | провайдер `hashicorp/aws`, эндпоинт S3 VK Cloud (регион `ru-msk`) |
| `variables.tf` | переменные для ключей доступа |
| `main.tf` | бакет и два объекта |
| `terraform.tfvars.example` | шаблон файла с ключами |

Ключи доступа вынесены в `terraform.tfvars`, который исключён из git через `.gitignore`.

## Запуск

```powershell
copy terraform.tfvars.example terraform.tfvars   # вписать ключи
terraform init
terraform plan
terraform apply
```

Удаление ресурсов: `terraform destroy`.
