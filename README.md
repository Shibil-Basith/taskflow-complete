# TaskFlow kubeadm lab

TaskFlow is a small task app. You can add, edit, complete, and delete tasks.
This project teaches manual code scanning, Jenkins builds, GitOps deployment, and monitoring.

The app uses **AWS RDS MySQL**. The cluster has **one control plane and one worker**.
Jenkins runs builds on its own server. There are no extra Jenkins agents.

## The two repositories

| Repository | What it contains |
| --- | --- |
| [Application](https://github.com/Shibil-Basith/taskflow-complete) | App, Dockerfile, Jenkinsfile, SQL file, and all guides |
| [GitOps](https://github.com/Shibil-Basith/student-app-gitops) | Deployment, Service, ConfigMap, Secret, and Ingress |

Use your own public copies of both repositories. Keep the app files at the application repository root.
The GitOps repository has only five plain `.yml` files. There is no Kustomize.

```text
App GitHub repo -> Jenkins server -> Docker Hub
                        |
                        +-> change image tag in GitOps repo
                                        |
                                      Argo CD
                                        |
                                 kubeadm worker -> RDS MySQL

Browser -> NGINX Ingress -> TaskFlow Service -> TaskFlow pod
```

## Follow this order

Each guide says what to do, why it is needed, and how to check the result.
Open the guides in the order shown below.

| Step | Guide or task | Result |
| --- | --- | --- |
| 1 | [Manual SonarQube scan](sonarqube.md) | Check the source code before building |
| 2 | [RDS setup](rds-setup.md) | Create the database, table, and starter tasks |
| 3 | Prepare the kubeadm cluster using your training notes | One control plane and one worker, both Ready |
| 4 | Install Helm, Argo CD, and community NGINX Ingress using your training notes | Deployment tools are ready |
| 5 | [Jenkins setup and build](jenkins.md) | Build, scan, push, and update the GitOps image tag |
| 6 | [Kubernetes and Argo CD deployment](kubernetes.md) | Open the app and check saved tasks |
| 7 | [Monitoring](monitoring.md) | See TaskFlow in Prometheus and Grafana |

## Machines and network

Use an Ubuntu EC2 server for manual scanning, MySQL client access, and Jenkins.
Keep Jenkins outside the Kubernetes cluster. Use two other EC2 instances for the control plane and worker.
The worker needs enough memory for TaskFlow, Argo CD, NGINX, and monitoring; 8 GB or more helps this full lab.
The control-plane taint can stay in place. The app runs on the worker.

Keep RDS private and make sure these EC2 machines can reach its VPC network.

| Port or connection | Allow access from |
| --- | --- |
| SSH, TCP 22 | Your own IP |
| Cluster node traffic | The cluster node security group, as taught in training |
| Kubernetes API, TCP 6443 | Cluster nodes and your admin machine |
| MySQL, TCP 3306 | Jenkins/project EC2 and cluster node security groups |
| Jenkins, TCP 8080 | Your IP; GitHub webhook ranges if you use a webhook |
| NGINX HTTP NodePort | Your IP, or an ALB security group in the optional extension |

The examples use NGINX HTTP NodePort `30080`. If your training uses another port, use that port in the URLs.
The nodes need outbound access to GitHub, package servers, and container registries.

## Check the cluster and tools

The kubeadm and tool installation commands are already in your training material.
They are not repeated here. Check the result on the control plane:

```bash
kubectl get nodes
helm version
kubectl get pods -n argocd
kubectl get pods -n ingress-nginx
```

You should have one Ready control plane and one Ready worker.
Use the [Argo CD project](https://github.com/argoproj/argo-cd), [Helm project](https://github.com/helm/helm),
and [community ingress-nginx project](https://github.com/kubernetes/ingress-nginx) used in your training.

Community ingress-nginx was retired in March 2026. We keep it for this training lab.
Use a maintained controller for a real public service. See the [Kubernetes notice](https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/).

## Database settings for this lab

| Setting | Value |
| --- | --- |
| Engine | AWS RDS MySQL |
| Port | `3306` |
| Database | `taskflow` |
| Existing master user | `admin` |
| Lab password | `PasswordOfRDS123` |
| RDS connection SSL/TLS | Disabled in this lab |

This is a private, disposable lab. Database traffic is unencrypted and the sample password is public.
Keep RDS private. The [RDS guide](rds-setup.md) shows the server setting needed for a non-SSL connection.
Kubeadm still manages its own internal certificates; those cluster settings are not changed.
TaskFlow has no login, so use private lab access.

## Files you will edit

| File | What to change |
| --- | --- |
| `Jenkinsfile` in the app repo | Your Docker Hub account, image name, GitOps URL, and Jenkins credential IDs |
| `configmap.yml` in GitOps | Your private RDS endpoint |
| `secret.yml` in GitOps | Your RDS login, if it differs from the lab values |
| Both image lines in GitOps `deployment.yml` | Your Docker Hub username; Jenkins writes the version tag |

The first image tag is `build-required`. Jenkins replaces it with `v1`, then `v2`, `v3`, and so on.
Do not deploy before the first image exists in Docker Hub.

## What to show at the end

- Manual SonarQube scan and Quality Gate result.
- MySQL table and three starter tasks.
- Successful Jenkins build and Trivy scan.
- A versioned Docker Hub image and the GitOps image-change commit.
- Argo CD showing Synced and Healthy.
- A task that stays after restarting the app pod.
- Prometheus TaskFlow target and a Grafana panel.

The app and database connection are checked locally before publishing.
You still need to run the AWS, Jenkins, and cluster steps in your own lab.
Stop or delete unused AWS resources after class. Removing pods does not remove RDS or its backups.

## Additional improvements

After the main lab works, you can add an AWS Application Load Balancer and a domain name.

```text
User -> ALB -> worker NodePort -> NGINX -> TaskFlow Service -> pod
```

1. Create an ALB target group with target type **Instances**, protocol **HTTP**, and the NGINX HTTP NodePort, such as `30080`.
2. Register the single worker EC2 instance. Use health check path `/healthz` and success code `200`.
3. Create the ALB in at least two subnets in different Availability Zones. The lab still has one worker target.
4. Forward its HTTP listener to the target group. Allow the ALB security group to reach the worker NodePort.
5. Wait for the target to become Healthy, then open the ALB DNS name.

The app Ingress has no fixed hostname, so it accepts the ALB endpoint.
This manual route does not need AWS Load Balancer Controller or extra application manifests.
See the [AWS target group guide](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html).

You can buy a domain and point a Route 53 **Alias A record** at the ALB.
For a subdomain with another DNS provider, use a CNAME to the ALB DNS name.
Do not put temporary ALB IP addresses into fixed A records.

For a real public service, use a maintained ingress controller, add app login,
use HTTPS with an ACM certificate, and enable RDS TLS with a database user that has limited permissions.
