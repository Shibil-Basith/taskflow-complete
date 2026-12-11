# TaskFlow student project

TaskFlow is a small task app. You can add, edit, complete, search, and delete tasks.
The app uses Flask. It saves tasks in AWS RDS MySQL.

Follow this one guide from start to finish. It uses two public repositories:

| Repository | What goes here |
| --- | --- |
| [taskflow-complete](https://github.com/Shibil-Basith/taskflow-complete) | App code, Dockerfile, Jenkinsfile, and this guide |
| [student-app-gitops](https://github.com/Shibil-Basith/student-app-gitops) | deployment.yml, service.yml, configmap.yml, secret.yml, ingress.yml |

There is only one README. The GitOps repository has only five plain YAML files.
No Kustomize, TaskFlow ServiceAccount, or TaskFlow ServiceMonitor file is needed.
Helm installs the internal resources needed by Argo CD, NGINX, and Prometheus.

```text
App GitHub repo -> Jenkins -> Docker Hub -> GitOps GitHub repo
                                             |
                                          webhook
                                             |
                                           Argo CD
                                             |
                                      kubeadm cluster -> AWS RDS

Browser -> NGINX Ingress -> TaskFlow Service -> TaskFlow pods
```

## Before you start

Use Ubuntu 24.04 on your EC2 machines. Keep them in the same VPC as RDS.
Use one tools EC2 machine for SonarQube and Jenkins, one control-plane EC2,
and two worker EC2 machines. Use at least 8 GB RAM on the tools machine and each worker,
and at least 2 CPUs and 4 GB RAM on the control plane. The full monitoring stack needs memory.
AWS resources cost money. Remove unused resources after class.

Create your own public copies of both repositories in GitHub. Use those URLs below.
Use fresh class machines for this guide. The setup scripts change system settings.

Set the EC2 security groups as follows:

| Traffic | Who needs access |
| --- | --- |
| SSH, TCP 22 | Your own IP |
| Cluster node traffic | Allow the cluster nodes to talk to each other using their node security group |
| Kubernetes API, TCP 6443 | Cluster nodes and your admin machine |
| NGINX HTTP, TCP 30080 | Your browser, and GitHub webhook IP ranges for step 8 |
| NGINX HTTPS, TCP 30443 | Only if you set up HTTPS |
| Jenkins, TCP 8080 | Your IP and GitHub webhook IP ranges |
| RDS MySQL, TCP 3306 | Tools EC2 security group and cluster node security group |

The nodes also need outbound internet access to pull images and packages.
The node-to-node rule covers the pod network, kubelet, and control-plane ports in this lab.
Do not open the RDS port or Kubernetes API to everyone.
GitHub lists its current webhook ranges in the `hooks` field of [this API](https://api.github.com/meta).

The app uses your existing RDS master user `admin`, with password `PasswordOfRDS123`.
This password is public and is only for a disposable private class lab.
TaskFlow has no login. Do not use the sample setup for real public data.

Important: community ingress-nginx was retired in March 2026 and gets no security fixes.
We keep it here because it is part of this class plan. This guide uses Kubernetes 1.35
and ingress-nginx chart 4.15.1, a combination listed in its last support table.
Use a maintained controller for a real public service. See the [retirement notice](https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/).

## Step 1. Clone the app on EC2 and scan it with SonarQube

Run these commands on the **tools EC2**. Replace both GitHub URLs with your own copies.

```bash
sudo apt-get update
sudo apt-get install -y git docker.io python3-venv mysql-client
sudo systemctl enable --now docker
git clone https://github.com/Shibil-Basith/taskflow-complete.git taskflow-app
git clone https://github.com/Shibil-Basith/student-app-gitops.git student-app-gitops
cd taskflow-app
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q --cov=app --cov-report=xml
```

Tests use temporary SQLite files. They do not need RDS yet.

For a class-only SonarQube server on this EC2:

```bash
printf 'vm.max_map_count=524288\nfs.file-max=131072\n' | sudo tee /etc/sysctl.d/99-sonarqube.conf
sudo sysctl --system
sudo docker run -d --name sonarqube --restart unless-stopped \
  -p 127.0.0.1:9000:9000 --ulimit nofile=131072:131072 --ulimit nproc=8192:8192 \
  -v sonarqube-data:/opt/sonarqube/data \
  -v sonarqube-extensions:/opt/sonarqube/extensions \
  -v sonarqube-logs:/opt/sonarqube/logs sonarqube:community
sudo docker logs -f sonarqube
```

Wait for SonarQube to be ready. Press Ctrl+C to stop watching the logs; the container keeps running.
Its embedded database is enough for this short lab, not a lasting SonarQube server.

On **your laptop**, open an SSH tunnel and keep it running:

```bash
ssh -i YOUR_KEY.pem -L 9000:127.0.0.1:9000 ubuntu@TOOLS_EC2_PUBLIC_IP
```

Open http://localhost:9000. First login is `admin` / `admin`. Change that password.
Create a local project with key `taskflow`, and create an analysis token.

Back on the **tools EC2**, from the `taskflow-app` folder:

```bash
read -rsp 'SonarQube token: ' SONAR_TOKEN
echo
sudo docker run --rm --network host \
  -e SONAR_HOST_URL=http://127.0.0.1:9000 -e SONAR_TOKEN="$SONAR_TOKEN" \
  -v "$PWD:/usr/src" sonarsource/sonar-scanner-cli:latest
unset SONAR_TOKEN
```

Open the project in SonarQube. Read the issues and Security Hotspots.
Fix the issues you find, scan again, and check the Quality Gate.
Keep a screenshot. This is the manual SAST step. SonarQube is not a Jenkins stage.

## Step 2. Put your details in Jenkinsfile

Create a public Docker Hub repository named `taskflow` in your account.
Edit the `environment` section in `Jenkinsfile`:

```groovy
DOCKERHUB_USERNAME = "YOUR_DOCKERHUB_USERNAME"
IMAGE_NAME = "taskflow"
GITOPS_REPO_URL = "https://github.com/YOUR_USERNAME/student-app-gitops.git"
GITOPS_BRANCH = "main"
DOCKERHUB_CREDENTIALS_ID = "dockerhub-creds"
GITOPS_CREDENTIALS_ID = "gitops-repo-creds"
```

The two credential values are Jenkins credential IDs, not passwords.
You will add the real tokens in Jenkins in step 7.
Also change the Docker Hub username in **both** image lines in the GitOps `deployment.yml`.
The initial `build-required` tag is a placeholder. The first Jenkins build replaces it with `v1`.

```bash
git add Jenkinsfile
git commit -m "Set my TaskFlow pipeline details"
git push origin main
```

Keep the app Dockerfile and Jenkinsfile at the repository root.
Image tags use the Jenkins build number: `v1`, `v2`, `v3`, and so on.
A failed build can leave a gap. Do not reset the job counter or reuse an old tag.

## Step 3. Create RDS and initialize the app database

In the AWS console, open RDS and create a **MySQL** database instance.
Use the same VPC as your EC2 machines. Keep Public access set to **No**.
Use master username `admin` and master password `PasswordOfRDS123` for this disposable class lab.
Use the same username and password in `secret.yml` and the commands below.
Allow port 3306 from the tools EC2 and cluster node security groups.
Wait until the instance is Available, then copy its endpoint.

No new MySQL user is needed for this class setup. The app connects as `admin`.
For a real service, AWS recommends using a separate user with only the needed permissions. See the [AWS account guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.MasterAccounts.html).
The bundled `certs/global-bundle.pem` is the public AWS RDS CA file.
The app checks the RDS certificate and hostname. See the [AWS MySQL TLS guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html).

On the **tools EC2**:

```bash
export RDS_HOST='YOUR_RDS_ENDPOINT'
mysql --host="$RDS_HOST" --port=3306 --user=admin --password \
  --ssl-mode=VERIFY_IDENTITY --ssl-ca="$PWD/certs/global-bundle.pem"
```

Enter `PasswordOfRDS123` when asked. Inside MySQL, run these commands:

```sql
CREATE DATABASE IF NOT EXISTS taskflow CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
exit;
```

From the app folder, create the task table using `admin`:

```bash
unset DATABASE_URL
export DB_HOST="$RDS_HOST" DB_PORT=3306 DB_NAME=taskflow
export DB_USER=admin DB_PASSWORD='PasswordOfRDS123'
export DB_SSL_CA="$PWD/certs/global-bundle.pem"
.venv/bin/python -m flask --app app init-db
mysql --host="$RDS_HOST" --port=3306 --user=admin --password \
  --ssl-mode=VERIFY_IDENTITY --ssl-ca="$DB_SSL_CA" taskflow -e 'SHOW TABLES;'
```

You should see the `task` table. The `init-db` command can be run again safely.
The database starts empty. Add real tasks from the app page after deployment.
This MySQL setup does not copy data from a database using a different engine.
If you use `DATABASE_URL`, its format is `mysql+pymysql://USER:PASSWORD@HOST:3306/taskflow?charset=utf8mb4`.
Separate `DB_*` values are simpler and handle password symbols safely.

In the **GitOps repository**, edit `configmap.yml` and set the real `DB_HOST`.
Keep `DB_NAME: "taskflow"`, `DB_PORT: "3306"`, and `DB_SSL_CA: "/app/certs/global-bundle.pem"`.
The supplied `secret.yml` already has `DB_USER: "admin"` and `DB_PASSWORD: "PasswordOfRDS123"`.
They must match your existing RDS master login. The database name is still `taskflow`.

If the app is already running, let Argo CD sync the updated Secret, then restart the pods to load the new username:

```bash
kubectl rollout restart deployment/taskflow -n taskflow
kubectl rollout status deployment/taskflow -n taskflow
```

For a first deployment, continue with the steps below.

Commit and push the GitOps image and endpoint changes:

```bash
cd ../student-app-gitops
git add deployment.yml configmap.yml
git commit -m "Set my image and RDS endpoint"
git push origin main
```

## Step 4. Create the kubeadm cluster

Use a **new control-plane EC2 and two new worker EC2 machines**.
On each of these three machines, install the node tools:

```bash
sudo apt-get update
sudo apt-get install -y git
git clone https://github.com/Shibil-Basith/taskflow-complete.git taskflow-app
cd taskflow-app
sudo bash scripts/setup-kubeadm-node.sh
```

Use your own app repository URL if you made a copy.
The script installs containerd, kubelet, kubeadm, and kubectl for Kubernetes 1.35.
It disables swap and sets the container runtime to use systemd cgroups.
Run it only on fresh class nodes. Docker on the tools EC2 is for builds; containerd on the cluster nodes runs pods.

On the **control plane only**, replace the private IP and run:

```bash
sudo kubeadm init --apiserver-advertise-address=CONTROL_PLANE_PRIVATE_IP \
  --pod-network-cidr=10.244.0.0/16 --kubernetes-version="$(kubeadm version -o short)"
mkdir -p "$HOME/.kube"
sudo cp /etc/kubernetes/admin.conf "$HOME/.kube/config"
sudo chown "$(id -u):$(id -g)" "$HOME/.kube/config"
kubectl apply -f https://github.com/flannel-io/flannel/releases/download/v0.28.11/kube-flannel.yml
```

The pod range must not overlap your VPC network. This example fits a VPC that uses a different range.
Flannel provides the pod network. Without it, the nodes will not become Ready.

Copy the `kubeadm join ...` command printed by `kubeadm init`.
Run that command with `sudo` on **each worker**.
If you lose the command, run `sudo kubeadm token create --print-join-command` on the control plane.

Back on the control plane:

```bash
kubectl get nodes
kubectl get pods -A
kubectl create namespace taskflow
```

Wait until all three nodes show Ready. Keep the normal control-plane taint; apps run on the two workers.
See the [kubeadm guide](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/) if a node does not join.

## Step 5. Install Helm, Argo CD, and NGINX Ingress

Run this on the **control plane** as the same user whose kubectl works:

```bash
curl -fLO https://get.helm.sh/helm-v3.19.4-linux-amd64.tar.gz
curl -fLO https://get.helm.sh/helm-v3.19.4-linux-amd64.tar.gz.sha256sum
sha256sum -c helm-v3.19.4-linux-amd64.tar.gz.sha256sum
tar -xzf helm-v3.19.4-linux-amd64.tar.gz
sudo install linux-amd64/helm /usr/local/bin/helm
helm version
helm repo add argo https://argoproj.github.io/argo-helm
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo update
helm upgrade --install argocd argo/argo-cd --version 10.20.9 \
  --namespace argocd --create-namespace --wait --timeout 10m
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx --version 4.15.1 \
  --namespace ingress-nginx --create-namespace \
  --set controller.replicaCount=2 --set controller.service.type=NodePort \
  --set controller.service.nodePorts.http=30080 \
  --set controller.service.nodePorts.https=30443 \
  --set controller.service.externalTrafficPolicy=Cluster --wait --timeout 10m
kubectl get pods -n argocd
kubectl get svc -n ingress-nginx
```

On a plain kubeadm cluster, a LoadBalancer Service does not get an AWS load balancer by itself.
We use NodePort for this lab. The app will open at `http://WORKER_PUBLIC_IP:30080`.
The Ingress has no fixed hostname, so an optional ALB endpoint can work too.

## Step 6. Install kube-prometheus-stack with Helm

Still on the **control plane**, from its `taskflow-app` folder:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --version 96.0.0 --namespace monitoring --create-namespace \
  -f helm/monitoring-values.yml --wait --timeout 15m
kubectl get pods -n monitoring
```

The supplied Helm values let Prometheus find TaskFlow pods through the Service and scrape `/metrics`.
There is no extra TaskFlow ServiceMonitor file. Targets will appear after the app is running.

## Step 7. Set up Jenkins, add its webhook, and build

Return to the **tools EC2**, in its app folder:

```bash
cd ~/taskflow-app
git pull --ff-only origin main
sudo bash scripts/setup-jenkins.sh
sudo cat /var/lib/jenkins/secrets/initialAdminPassword
sudo -u jenkins -H docker version
sudo -u jenkins -H trivy --version
```

The script installs Java 21, Jenkins, Docker, and Trivy.
This class setup lets the Jenkins user use Docker, which gives it powerful host access.
Keep this tools machine separate from the cluster and use it only for the lab.

Open `http://TOOLS_EC2_PUBLIC_IP:8080` from your allowed IP.
Unlock Jenkins, install the suggested plugins, and create your admin user.
Check that Pipeline, Git, GitHub, and Credentials Binding plugins are installed.

In **Manage Jenkins -> Credentials**, add these as **Username with password**:

| Credential ID | Username | Password field |
| --- | --- | --- |
| `dockerhub-creds` | Your Docker Hub username | Docker Hub token with push access |
| `gitops-repo-creds` | Your GitHub username | GitHub token with Contents read/write access to your GitOps repo |

Use the IDs you set in the Jenkinsfile. Do not paste tokens into GitHub code.
Make sure the token is allowed by the GitOps branch rules.

Create a **Pipeline** job named `taskflow`:

1. Set Pipeline to **Pipeline script from SCM** and SCM to **Git**.
2. Enter your application repository URL. Do not use the GitOps URL here.
3. Set branch to `*/main` and Script Path to `Jenkinsfile`.
4. Enable **GitHub hook trigger for GITScm polling**.
5. Save the job.

In the **application GitHub repository**, open **Settings -> Webhooks -> Add webhook**:

- Payload URL: `http://TOOLS_EC2_PUBLIC_IP:8080/github-webhook/`
- Content type: `application/json`
- Event: push

GitHub must be able to reach this port. Check the webhook Recent Deliveries for a successful response.
This is a class HTTP example. Use trusted HTTPS when running a lasting Jenkins server.

Select **Build Now** for the first build.
Jenkins checks out the app, runs tests, builds the image, scans it with Trivy,
pushes `YOUR_DOCKERHUB_USERNAME/taskflow:v1`, and updates both image lines in GitOps `deployment.yml`.
The GitOps update is a separate Git commit pushed by Jenkins.
The next job run uses `v2`, then `v3`.
Trivy stops the build for fixable HIGH or CRITICAL findings. Its `--ignore-unfixed` rule keeps unfixed findings from blocking this lab.
If the scan fails, update the affected package or base image and build again.

Check Docker Hub for the new tag. Check the GitOps commit and both image lines.
Do not deploy until the tag exists. Jenkins does not connect to RDS or Kubernetes.

## Step 8. Create the Argo CD app and add the GitOps webhook

On the **control plane**, read the first Argo CD password:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath='{.data.password}' | base64 --decode
echo
kubectl -n argocd port-forward svc/argocd-server 8081:443
```

Keep that command running. On **your laptop**, open another SSH tunnel:

```bash
ssh -i YOUR_KEY.pem -L 8081:127.0.0.1:8081 ubuntu@CONTROL_PLANE_PUBLIC_IP
```

Open https://localhost:8081. This local lab endpoint uses Argo CD's self-signed certificate.
Login as `admin` with the first password and change it.

Create an Argo CD application with these settings:

| Field | Value |
| --- | --- |
| Application name | `taskflow` |
| Project | `default` |
| Repository URL | Your **GitOps** repository URL |
| Revision | `main` |
| Path | `.` |
| Source type | `Directory`, with Recurse off |
| Cluster | `https://kubernetes.default.svc` |
| Namespace | `taskflow` |
| Sync policy | Automatic, with Self Heal |

Select Create, then Sync if needed. Argo CD applies the five plain manifests.
Keep pruning off for the first run if you are moving from an older version of the project.
The app should become Synced and Healthy. Three TaskFlow pods should be Ready.

Now set up the webhook. On the **control plane**, use another terminal:

```bash
WEBHOOK_SECRET=$(openssl rand -hex 32)
kubectl -n argocd patch secret argocd-secret --type merge \
  -p "{\"stringData\":{\"webhook.github.secret\":\"$WEBHOOK_SECRET\"}}"
printf 'Copy this value into the GitHub webhook Secret field: %s\n' "$WEBHOOK_SECRET"
kubectl -n argocd create ingress argocd-webhook --class=nginx \
  --rule='/api/webhook=argocd-server:443' --dry-run=client -o yaml | kubectl apply -f -
kubectl -n argocd annotate ingress argocd-webhook \
  nginx.ingress.kubernetes.io/backend-protocol=HTTPS \
  nginx.ingress.kubernetes.io/ssl-redirect=false --overwrite
```

This small infrastructure Ingress exposes only `/api/webhook`. The dashboard stays behind your SSH tunnel.
In the **GitOps GitHub repository**, add a webhook:

- Payload URL: `http://WORKER_PUBLIC_IP:30080/api/webhook`
- Content type: `application/json`
- Secret: the random value printed above, not the database password
- Event: push

Save the webhook, then run `unset WEBHOOK_SECRET` on the control plane.
Check Recent Deliveries in GitHub. A successful delivery should return 2xx.
The NodePort must be reachable from GitHub's webhook IP ranges.
This class endpoint uses HTTP with signed payloads. Use trusted HTTPS for a real service.

A webhook asks Argo CD to refresh quickly. Automatic sync then applies the new image tag.
Image pulls and rolling updates still take time; this is not an instant zero-second deployment.
Without the webhook, Argo CD can still notice changes by polling.
See the [Argo CD webhook guide](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/).

Open `http://WORKER_PUBLIC_IP:30080` and add a task.
On the control plane, check the app and restart its pods:

```bash
kubectl get pods,svc,ingress -n taskflow
kubectl rollout restart deployment/taskflow -n taskflow
kubectl rollout status deployment/taskflow -n taskflow
```

Refresh the browser. Your task should stay because RDS keeps the data.
Push a small app change to trigger Jenkins. Watch the new Docker tag, GitOps commit,
webhook delivery, and Argo CD rolling update.

## Check Prometheus and Grafana

On the control plane, run these in separate terminals:

```bash
kubectl -n monitoring port-forward svc/kube-prometheus-stack-prometheus 9090:9090
```

```bash
kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80
```

On your laptop, open an SSH tunnel:

```bash
ssh -i YOUR_KEY.pem -L 9090:127.0.0.1:9090 -L 3000:127.0.0.1:3000 ubuntu@CONTROL_PLANE_PUBLIC_IP
```

Open http://localhost:9090. Find the `taskflow` job on the Targets page.
All three app targets should be up. Use the app, wait for a few scrapes, and query:

```promql
sum(rate(taskflow_http_requests_total[5m]))
```

Open http://localhost:3000 for Grafana. The user is `admin`.
Read its generated password on the control plane:

```bash
kubectl -n monitoring get secret kube-prometheus-stack-grafana \
  -o jsonpath='{.data.admin-password}' | base64 --decode
echo
```

Use the included cluster dashboards. You can create a TaskFlow panel with the same Prometheus query.

## Optional. Put an AWS ALB in front of NGINX

Do this after the main project works. It is an extra networking task.
For a real public service, first replace the retired ingress-nginx controller and add app login.

```text
Browser -> ALB listener -> worker NodePort 30080 -> NGINX -> TaskFlow Service -> pods
```

1. In EC2 -> Target Groups, create a target group with target type **Instances**, protocol **HTTP**, port **30080**, and the cluster VPC.
2. Register both worker EC2 instances on port 30080. Use health check path `/healthz` and success code `200`.
3. Create an Application Load Balancer in at least two subnets in different Availability Zones. Use internet-facing only if you need public access.
4. Add an HTTP port 80 listener and forward it to this target group.
5. Allow the ALB security group to reach the workers on TCP 30080. Allow visitors to reach the ALB listener.
6. Wait for both targets to become Healthy. Open `http://YOUR_ALB_DNS_NAME`.

The supplied app Ingress has no fixed host, so it accepts the ALB hostname and the health check Host header.
The ALB points at the NGINX NodePort, not the app's ClusterIP or pod IPs.
This manual class path does not require AWS Load Balancer Controller, extra IAM roles, or an `alb` Ingress class.
If you add or replace worker nodes, update the target group yourself.
See the [AWS ALB target group guide](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html).

You can also buy a domain. In Route 53, create an **Alias A record** pointing to the ALB.
With another DNS provider, a subdomain CNAME can point to the ALB DNS name.
Do not copy the ALB's temporary IP addresses into fixed A records.
For HTTPS, request an ACM certificate in the ALB's Region, validate the domain,
and add an HTTPS 443 listener with that certificate. You can then redirect HTTP to HTTPS at the ALB.

## If something fails

| Problem | Check |
| --- | --- |
| RDS connection fails | Private endpoint, DB user, password, security groups, and VPC route |
| Node is NotReady | Flannel, containerd, swap, and node-to-node network access |
| Pod is stuck in init-db | RDS access, the admin login, and the taskflow database |
| ImagePullBackOff | The Docker Hub username and tag exist and the image is public |
| Jenkins cannot push GitOps | Token Contents permission, credential ID, and branch rules |
| NGINX gives 404 | Ingress class nginx and the Ingress route |
| Argo CD webhook fails | Correct repo, /api/webhook path, random secret, reachable NodePort, and auto-sync |
| Prometheus has no TaskFlow targets | App pods Ready, Service port named http, and the supplied Helm values installed |
| ALB targets are unhealthy | Worker NodePort, /healthz path, target registration, and security groups |

```bash
kubectl describe pod -n taskflow -l app=taskflow
kubectl logs deployment/taskflow -n taskflow -c init-db
kubectl logs deployment/taskflow -n taskflow -c taskflow
kubectl get events -n taskflow --sort-by=.lastTimestamp
```

The app has 20 passing local backend tests. Its desktop and phone pages were also checked in a real browser.
MySQL 8.0 was also tested locally with task changes, Unicode, saved data, concurrent table setup, and verified TLS.
The install scripts, YAML, Helm values, and Jenkins image edits are checked locally.
Live EC2, RDS, Jenkins, SonarQube, and cluster installation must still be tested in your AWS class environment.
No AWS resources are created just by downloading this project.

At the end, keep pictures of SonarQube, Jenkins, Docker Hub tags, Argo CD,
the running app, saved tasks after restart, and Prometheus targets. Hide tokens and passwords.
Delete unused class AWS resources when you are done. Deleting app pods does not delete RDS or its backups.
