# Лабораторная работа №4. Запуск приложения в Kubernetes

Flask-приложение из первой лабораторной развёртывается в двух репликах. Страница показывает счётчик посещений и имя Pod. Счётчик хранится в памяти каждого Pod, поэтому у реплик отдельные значения, а при пересоздании Pod его счётчик начинается заново.

## Манифесты

| Файл | Назначение |
|---|---|
| `k8s/namespace.yaml` | Создаёт отдельный namespace `lab4` |
| `k8s/deployment.yaml` | Запускает два Pod с Flask, задаёт лимиты и проверки `/health` |
| `k8s/service.yaml` | Создаёт внутренний Service. Порт 80 направляется на порт приложения 8000 |

Исходный код находится в `app/`, точка входа — `wsgi.py`. Образ собирается по `Dockerfile`.

## 1. Практика с Kubernetes

Пройдите шаги запуска кластера, создания Deployment и доступа к приложению. Для тренировки используйте [Hello Minikube](https://kubernetes.io/docs/tutorials/hello-minikube/) и [Kubernetes Basics](https://kubernetes.io/docs/tutorials/kubernetes-basics/). Ниже те же операции выполняются на приложении из лабораторной.

## 2. Локальный запуск в Minikube

Запустите Docker Desktop в режиме Linux-контейнеров. Понадобятся [Minikube](https://minikube.sigs.k8s.io/docs/start/) и `kubectl`. Выполните в PowerShell из папки проекта:

```powershell
minikube start -p lab4 --driver=docker --keep-context --cpus=2 --memory=3072
docker build -t lab4-web:1.0.0 .
minikube image load lab4-web:1.0.0 -p lab4

kubectl --context lab4 apply -f k8s/namespace.yaml
kubectl --context lab4 apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl --context lab4 -n lab4 rollout status deployment/lab4-web --timeout=120s
kubectl --context lab4 -n lab4 get 'pods,service'
kubectl --context lab4 -n lab4 port-forward service/lab4-web 8004:80
```

Оставьте `port-forward` в отдельном окне и откройте [localhost:8004](http://localhost:8004/). Обновление страницы увеличивает счётчик. Запрос к `/api/info` позволяет увидеть имя Pod и текущее значение.

Если версия `kubectl` отличается от версии кластера более чем на один минорный выпуск, замените в локальных командах `kubectl --context lab4` на `minikube -p lab4 kubectl -- --context lab4`. Minikube подберёт клиент под версию кластера. [Совместимость версий Kubernetes](https://kubernetes.io/releases/version-skew-policy/#kubectl)

```powershell
curl.exe -fsS http://localhost:8004/health
curl.exe -fsS http://localhost:8004/api/info
```

`port-forward` выбирает один Pod сервиса на время соединения. Для проверки обеих реплик внутри кластера посмотрите EndpointSlice сервиса.

## 3. Управление через kubectl

```powershell
kubectl --context lab4 -n lab4 get pods -l app=lab4-web -o wide
kubectl --context lab4 -n lab4 get endpointslice -l kubernetes.io/service-name=lab4-web
kubectl --context lab4 -n lab4 logs deployment/lab4-web --tail=20

kubectl --context lab4 -n lab4 scale deployment/lab4-web --replicas=3
kubectl --context lab4 -n lab4 rollout status deployment/lab4-web --timeout=120s

kubectl --context lab4 -n lab4 set env deployment/lab4-web APP_VERSION=1.1.0
kubectl --context lab4 -n lab4 rollout status deployment/lab4-web --timeout=120s
kubectl --context lab4 -n lab4 rollout history deployment/lab4-web
kubectl --context lab4 -n lab4 rollout undo deployment/lab4-web
kubectl --context lab4 -n lab4 rollout status deployment/lab4-web --timeout=120s
kubectl --context lab4 -n lab4 scale deployment/lab4-web --replicas=2
```

- `apply` создаёт или обновляет ресурсы по YAML. `get` показывает их состояние, а `logs` выводит журнал контейнера.
- `scale` меняет количество реплик. Deployment создаёт недостающие Pod, если одна из реплик пропала.
- `set env` меняет шаблон Pod и запускает обновление. `rollout status` ждёт готовности, `history` показывает ревизии, `undo` возвращает предыдущую ревизию.
- Readiness probe определяет, можно ли направлять запросы на Pod. Liveness probe проверяет, нужно ли перезапустить контейнер.

Чтобы остановить локальный кластер, завершите `port-forward` через Ctrl+C и выполните `minikube stop -p lab4`. Повторный запуск сохраняет ресурсы кластера.

## 4. Развёртывание в Yandex Cloud

Нужны кластер **Managed Service for Kubernetes** с группой узлов Linux AMD64, реестр **Container Registry** и настроенный CLI `yc`. Учётной записи, которая публикует образ, нужны права на загрузку образов. Сервисному аккаунту узлов нужна роль `container-registry.images.puller` на реестр или его каталог. [Создание кластера и группы узлов](https://yandex.cloud/ru/docs/managed-kubernetes/quickstart) · [Аутентификация в реестре](https://yandex.cloud/ru/docs/container-registry/operations/authentication)

Соберите образ и отправьте его в свой реестр. Подставьте идентификаторы кластера и реестра.

```powershell
$registryId = '<идентификатор реестра>'
$clusterId = '<идентификатор кластера>'
$image = "cr.yandex/$registryId/lab4-web:1.0.0"

yc container registry configure-docker
docker build --platform linux/amd64 -t $image .
docker push $image

yc managed-kubernetes cluster get-credentials $clusterId --external
kubectl config get-contexts
```

Подставьте имя облачного контекста из списка. `set image --local` подставляет адрес образа перед применением манифеста.

```powershell
$context = '<имя контекста Yandex Cloud>'
kubectl --context $context apply -f k8s/namespace.yaml
kubectl --context $context apply -f k8s/service.yaml
kubectl set image -f k8s/deployment.yaml "web=$image" --local -o yaml |
    kubectl --context $context apply -f -
kubectl --context $context -n lab4 rollout status deployment/lab4-web --timeout=120s
kubectl --context $context -n lab4 get 'pods,service'
kubectl --context $context -n lab4 port-forward service/lab4-web 8004:80
```

Откройте [localhost:8004](http://localhost:8004/) и проверьте `/health`. Для команд управления из раздела 3 укажите облачный контекст вместо `lab4`. [Подключение к кластеру Yandex Cloud](https://yandex.cloud/ru/docs/managed-kubernetes/operations/connect/)
