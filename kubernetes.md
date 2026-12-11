# Deploy TaskFlow with Argo CD

[Back to the main guide](README.md)

We will let Argo CD read the GitOps repository and create the app resources.
This keeps the cluster in sync with the files in GitHub.
Jenkins builds images; Argo CD deploys them.

## 1. Check the cluster and tools

Use the kubeadm cluster from your training: **one control plane and one worker**.
Kubeadm, Helm, Argo CD, and community NGINX Ingress should already be installed.
Their installation commands are not repeated here.

On the control plane:

```bash
kubectl get nodes
kubectl get pods -n argocd
kubectl get pods -n ingress-nginx
kubectl get ingressclass
```

Both nodes should be Ready. The Ingress class used by the project is `nginx`.
The app Deployment uses one replica for this single-worker lab.

## 2. Check GitOps before deploying

Your GitOps `main` branch must contain these five files:

| File | Why it is needed |
| --- | --- |
| `configmap.yml` | Holds the RDS endpoint, port, and database name |
| `secret.yml` | Holds the `admin` username and lab password |
| `deployment.yml` | Starts TaskFlow and checks its health |
| `service.yml` | Gives the app a stable address inside the cluster |
| `ingress.yml` | Sends browser requests from NGINX to the app Service |

Check that `DB_HOST` is your real RDS endpoint and Jenkins has written a real image tag in both image lines.
Do not deploy the starting `build-required` tag.
The RDS SQL setup should already have created the three starter tasks.

## 3. Create the namespace

Run this once on the control plane. It also works if the namespace already exists:

```bash
kubectl create namespace taskflow --dry-run=client -o yaml | kubectl apply -f -
```

The five manifests use this namespace. No separate namespace YAML file is needed.

## 4. Open Argo CD

Read the first admin password for a new Argo CD installation:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath='{.data.password}' | base64 --decode
echo
```

If you already changed the password, use your saved password instead.
Use your class method to open the dashboard. For local access, run this on the control plane:

```bash
kubectl -n argocd port-forward svc/argocd-server 8081:443
```

Keep that terminal open. From your laptop, open an SSH tunnel:

```bash
ssh -i YOUR_KEY.pem -L 8081:127.0.0.1:8081 ubuntu@CONTROL_PLANE_PUBLIC_IP
```

Open `https://localhost:8081`. The dashboard uses its normal local Argo CD certificate.
This is separate from the RDS connection, which does not use SSL in this lab.
Log in as `admin` and change the first password if needed.

## 5. Create the Argo CD application in the UI

1. Select **New App**.
2. Enter the settings below.
3. Select **Create**.
4. Open the app and select **Sync** if the first sync has not started.

| UI field | Value |
| --- | --- |
| Application Name | `taskflow` |
| Project Name | `default` |
| Sync Policy | `Automatic` |
| Self Heal | Enabled |
| Repository URL | Your GitOps repository URL |
| Revision | `main` |
| Path | `.` |
| Source type | `Directory` |
| Directory Recurse | Off |
| Cluster URL | `https://kubernetes.default.svc` |
| Namespace | `taskflow` |

Use the GitOps repository, not the application repository.
It has plain YAML files at its root, so Path is `.` and source type is Directory.
If the repository is private, add its read credential in **Settings -> Repositories** first.
For this class, both repositories can be public.

Keep pruning off for the first sync if you are moving from an older version of the project.
Wait for Argo CD to show **Synced** and **Healthy**.
See the [Argo CD Directory guide](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/) for the source settings.

## 6. Check the running app

```bash
kubectl get pods,svc,ingress -n taskflow
kubectl rollout status deployment/taskflow -n taskflow
kubectl logs deployment/taskflow -n taskflow -c init-db
kubectl logs deployment/taskflow -n taskflow -c taskflow
```

The `init-db` container checks that the table exists. Then the app starts.
The app pod should show Ready. Its database readiness check is `/readyz`.

## 7. Open TaskFlow through NGINX

On kubeadm, the NGINX controller must be reachable through a NodePort or another method set up in training.
A plain LoadBalancer Service does not create an AWS load balancer by itself.
Check the controller Service:

```bash
kubectl get svc ingress-nginx-controller -n ingress-nginx
```

Find its HTTP NodePort. The examples use `30080`.
Allow your IP to reach that port in the worker security group.
Open `http://WORKER_PUBLIC_IP:30080` in the browser, using your actual port if different.
The app Ingress has no fixed hostname and uses HTTP.

You should see the three starter tasks. Add a task and mark it complete.
Check the health routes from an allowed machine:

```bash
curl http://WORKER_PUBLIC_IP:30080/healthz
curl http://WORKER_PUBLIC_IP:30080/readyz
```

Both should return HTTP 200 when the database is ready.

## 8. Check that RDS keeps the data

Restart the Deployment:

```bash
kubectl rollout restart deployment/taskflow -n taskflow
kubectl rollout status deployment/taskflow -n taskflow
```

Refresh the browser. Your task should stay because it is stored in RDS.
If you change the Secret or ConfigMap later, let Argo CD sync it, then restart the Deployment to load the new environment values.

## 9. Try the full update flow

Push a small app change and run the Jenkins job.
Check the new Docker image tag and the GitOps image-change commit.
Argo CD will notice the Git change and deploy it because automatic sync is enabled.
It can take a few minutes. You can select **Refresh**, then **Sync**, for a manual class check.
No Argo CD webhook is needed for the basic lab.

## If deployment fails

| Problem | Check |
| --- | --- |
| Init container keeps restarting | RDS endpoint, admin login, port 3306, and non-SSL transport setting |
| ImagePullBackOff | The Docker Hub image is public and the tag exists |
| NGINX returns 404 | Ingress class `nginx` and the correct HTTP NodePort |
| Argo CD cannot render files | GitOps URL, revision `main`, Path `.`, and Directory source |
| App is not Ready | MySQL database `taskflow` exists and the worker can reach RDS |

```bash
kubectl describe pod -n taskflow -l app=taskflow
kubectl get events -n taskflow --sort-by=.lastTimestamp
```

[Next: add monitoring](monitoring.md) | [Back to the main guide](README.md)
