# TaskFlow Kubernetes files

This repository runs **TaskFlow** with plain Kubernetes YAML.
It uses only Deployment, Service, ConfigMap, Secret, and Ingress files.
It uses your existing **NGINX Ingress controller**.
There is no Kustomize, ServiceAccount, RBAC, or ServiceMonitor file.

The app code is in [TaskFlow](https://github.com/Shibil-Basith/TaskFlow).
The image is `shibilbasith11/taskflow`.
The database stays in **AWS RDS PostgreSQL**. There is no database pod.

Use this README after the app README.
These commands use a Linux shell, such as Ubuntu or WSL.
Run them from the `student-app-gitops` folder.

## 1. What you need

- A working Kubernetes cluster. `kubectl get nodes` must work.
- The NGINX Ingress controller already running in that cluster.
- A private RDS PostgreSQL database that the cluster can reach.
- Both updated repositories pushed to your GitHub account.
- A public Docker Hub image from a successful Jenkins run.
- Argo CD already running, if you want automatic GitOps deployment.

This project does not create an AWS account, RDS instance, cluster, or Ingress controller.
Use the ones from your class.
TaskFlow is a shared class demo. It has no login. Use a private lab.

## 2. The files

```text
base/
  deployment.yaml       Three app pods, with database setup inside each pod
  service.yaml          Service port 80, app port 5000
  configmap.yaml        RDS endpoint and database name
  ingress.yaml          NGINX Ingress for the app
examples/
  secret.yaml           Secret example with placeholder values only
README.md
```

The `base` folder is just a folder of plain YAML files.
The Secret example is outside `base` so Argo CD does not apply its placeholders.
Create the real Secret with the command below.

If you used an earlier version of this package, read section 12 before pushing changes.

## 3. Set your repository and image names

If you use your own accounts:

1. Change the Docker Hub username in both image lines in `base/deployment.yaml`.
2. Make the same change to `DOCKER_IMAGE` in the app's Jenkinsfile.
3. Set `GITOPS_REPO_URL` in that Jenkinsfile to your GitOps repository URL.

Keep the image name `taskflow`, branch `main`, and file path `base/deployment.yaml`.
Push both updated repositories before the first Jenkins run.

## 4. Set the RDS details

Edit `base/configmap.yaml`:

```yaml
data:
  DB_HOST: "YOUR_PRIVATE_RDS_ENDPOINT"
  DB_PORT: "5432"
  DB_NAME: "taskflow"
  DB_SSLMODE: "require"
```

Use the database name that already exists in RDS.
Use only the endpoint hostname in `DB_HOST`. Do not add `https://` or a port.
Keep the username and password out of this file.

Check these items in AWS:

1. The RDS engine is PostgreSQL.
2. The database and user exist.
3. The user can connect and create the `task` table in that database.
4. The RDS security group allows TCP 5432 from your cluster's network source.
5. The cluster can reach the private RDS network and resolve the endpoint.

The source is often the worker node security group. Some clusters use pod security groups.
Keep the database private. Do not open port 5432 to everyone.
`require` encrypts the database connection.
For server identity checks too, use `verify-full` and mount an AWS CA file in both containers.
See the [AWS RDS SSL guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html).

## 5. Create the namespace and real Secret

Create the namespace with a command. No namespace YAML file is needed.

```bash
kubectl create namespace taskflow --dry-run=client -o yaml | kubectl apply -f -
```

Enter the RDS login in a private terminal. The password is hidden as you type.

```bash
read -rp 'RDS user: ' RDS_USER
read -rsp 'RDS password: ' RDS_PASSWORD
echo
kubectl -n taskflow create secret generic taskflow-secret \
  --from-literal=DB_USER="$RDS_USER" \
  --from-literal=DB_PASSWORD="$RDS_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -
unset RDS_USER RDS_PASSWORD
kubectl get secret taskflow-secret -n taskflow
```

Do not commit real passwords to GitHub.
Do not apply `examples/secret.yaml` with its placeholder values.
The example shows the Secret name and keys for learning.
Do not add `DATABASE_URL` to the Secret when using these separate RDS settings.

## 6. Set the NGINX Ingress hostname

The existing Ingress file uses `ingressClassName: nginx`.
Check that your controller uses that class:

```bash
kubectl get ingressclass
kubectl get svc -n ingress-nginx
```

Use your controller's real namespace if it is different.
Edit `base/ingress.yaml`. Replace `taskflow.example.com` with your lab hostname.
Point that hostname at the external address of the NGINX Ingress controller.

The supplied Ingress uses HTTP for the class lab.
For a public service, add HTTPS and app login first.

Commit and push your non-secret changes:

```bash
git add base/
git commit -m "Set TaskFlow RDS and Ingress details"
git push origin main
```

## 7. Run Jenkins first

Follow the Jenkins section in the app README.
Jenkins tests the app, builds and scans the image, pushes it, and changes this repository.
It must set both Deployment image lines to the same real tag.

```bash
git pull --ff-only origin main
grep 'image:' base/deployment.yaml
```

Both lines should look like `shibilbasith11/taskflow:12-a1b2c3d`.
Your tag will differ.
The sample `latest` value is only a starting value. Jenkins does not push `latest`.
Wait for a real image tag before deployment.

## 8. Deploy the plain YAML files

You can apply the files directly:

```bash
kubectl apply -f base/
kubectl rollout status deployment/taskflow -n taskflow --timeout=300s
kubectl get pods,svc,ingress -n taskflow
```

Create the real Secret first. Do not run `kubectl apply -R -f .` because that would also apply the Secret example.

For automatic GitOps, use your existing Argo CD web page instead:

1. Create an application named `taskflow`, or edit your existing one.
2. Use project `default` and your GitOps repository URL.
3. Use revision `main` and path `base`.
4. Set the source type to **Directory**. Leave Recurse off.
5. Use your cluster and destination namespace `taskflow`.
6. Enable automatic sync and self-heal for normal class use.
7. Create the application and select Sync.

If the repository is private, add a read credential under **Settings -> Repositories** first.
Do not put the token in YAML.
You do not need an Argo CD Application YAML file in this repository.
Argo CD reads the four plain files in `base`. The real Secret stays separate.
See the [Argo CD Directory guide](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Each pod first runs its `init-db` container to create the task table if needed.
A PostgreSQL lock lets the three pods do this safely at the same time.
Old tasks are kept. Then the app container starts.

## 9. Open TaskFlow

Open the hostname from your Ingress file in the browser.
For a lab without DNS, test with the controller's address and your Ingress hostname:

```bash
curl -H 'Host: taskflow.example.com' http://YOUR_NGINX_EXTERNAL_ADDRESS/healthz
```

Use the real host if you changed it.
For browser access without DNS, add the hostname and controller IP to your computer's hosts file,
or use port forwarding:

```bash
kubectl port-forward svc/taskflow -n taskflow 8080:80
```

Then open [http://localhost:8080](http://localhost:8080). Keep the terminal open.

Add a task, edit it, mark it complete, and refresh the page.
Restart the app pods to check that RDS keeps the task:

```bash
kubectl rollout restart deployment/taskflow -n taskflow
kubectl rollout status deployment/taskflow -n taskflow
```

Start port forwarding again if its connection closes. Refresh the page. Your task should stay.

With port forwarding running, check these routes from another terminal:

```bash
curl http://localhost:8080/healthz
curl http://localhost:8080/readyz
curl http://localhost:8080/tasks
```

`/readyz` should return 200 with `status: ready` and `database: connected`.

## 10. Make updates

Change app code, test it, and push it to the app repository.
Jenkins pushes a new image and commits both new image tags here.
Argo CD then applies the change. If you deploy manually, pull the change and run `kubectl apply -f base/` again.

If the RDS ConfigMap or Secret changes, restart the Deployment after the new values are applied:

```bash
kubectl rollout restart deployment/taskflow -n taskflow
```

To roll back, revert the Jenkins image-change commit in Git and push it.
Both image lines must use the same old tag. That image must still exist in Docker Hub.

## 11. Fix common problems

| Problem | What to check |
| --- | --- |
| `CreateContainerConfigError` | ConfigMap and Secret names and keys |
| `ImagePullBackOff` | The image tag exists and can be pulled |
| `Init:CrashLoopBackOff` | RDS settings, network, and table creation permission |
| App is not Ready | RDS access and the `task` table |
| Ingress returns 404 | Hostname, NGINX class, and Service port |
| Argo CD cannot read Git | Repository URL, branch, and read token |
| Argo CD tries Kustomize | Remove the old kustomization file and select Directory |

```bash
kubectl describe pod -n taskflow -l app=taskflow
kubectl logs deployment/taskflow -n taskflow -c init-db
kubectl logs deployment/taskflow -n taskflow -c taskflow
kubectl get events -n taskflow --sort-by=.lastTimestamp
```

## 12. If you used the earlier ZIP

Copying files over an old folder does not remove old files.
Remove these old files from your GitOps clone before pushing the new version:

```text
base/kustomization.yaml
base/servicemonitor.yaml
base/namespace.yaml
base/secret.yaml
argocd/application.yaml
```

Use `examples/secret.yaml` as the new Secret example. Keep the real Secret in the cluster.
Commit file removals too, using `git add -A`, before pushing.

If the old version is already managed by Argo CD, first turn off automatic sync and pruning.
Keep the existing namespace safe before removing its old tracked file:

```bash
kubectl annotate namespace taskflow \
  argocd.argoproj.io/sync-options='Prune=false,Delete=false' \
  argocd.argoproj.io/compare-options=IgnoreExtraneous --overwrite
```

Then push the new files and removals. Change the Argo CD source to Directory.
Run the first sync with pruning off so the existing namespace and Secret are kept.
If the old TaskFlow ServiceMonitor was deployed, remove that resource separately when it is no longer needed.
The new package does not install monitoring resources.

## 13. Finish the project

Keep pictures of the app, passing tests, Jenkins result, Docker Hub tag,
three ready app pods, and working NGINX Ingress.
Show that a task stays after the pods restart.
If you use Argo CD, also show its Synced and Healthy state.
Hide all passwords and tokens in pictures.

Stop unused AWS resources after class to avoid charges.
Removing the Kubernetes app does not delete RDS or its backups.
