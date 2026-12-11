# TaskFlow student project

This repository holds the complete starter package for the TaskFlow project.
It includes two source folders. Use each folder as its own repository for the Jenkins and GitOps setup.
The Jenkinsfile is written for the application folder as its own repository, not for this package root.
The application name is `taskflow`.
The Docker Hub image is `shibilbasith11/taskflow`.
Your real database stays in AWS RDS PostgreSQL.

## What is inside

- `TaskFlow/`: the working app, web page, tests, Dockerfile, and Jenkinsfile.
- `student-app-gitops/`: plain Deployment, Service, ConfigMap, Secret example, and NGINX Ingress files.
- `preview/`: desktop and phone pictures of the app with sample tasks.
- `TEST-RESULTS.md`: what was tested and what still needs your live setup.
- `DEVOPS-CHANGES.md`: the small changes made to connect the two repositories.

Each source folder has its own README in simple English.

- [Application README](TaskFlow/README.md)
- [Kubernetes README](student-app-gitops/README.md)

This version uses plain YAML. It has no Kustomize, ServiceAccount, RBAC, ServiceMonitor, or Argo CD Application YAML.
The existing NGINX Ingress controller is used. Argo CD can read the plain `base` folder directly.
If you used the earlier ZIP, read the update steps in the GitOps README before pushing new files.

## Start here

1. Read `TaskFlow/README.md`.
2. Run the app locally with the SQLite practice database.
3. Add, edit, complete, and delete a task. Run the tests.
4. Put the two folders in two separate GitHub repositories. Copy hidden files too.
5. Use your own Docker Hub and GitHub names in the places listed in the READMEs.
6. Push both repositories before you run Jenkins.
7. Read `student-app-gitops/README.md`.
8. Set the RDS endpoint. Create the Kubernetes Secret with your real database login.
9. Run Jenkins. It tests, builds, scans, pushes, and changes the GitOps image tag.
10. Set the hostname for the existing NGINX Ingress controller.
11. Deploy with plain `kubectl apply -f base/`, or let Argo CD read `base` as a Directory.
12. Open it with port forwarding. Check that tasks stay after the app pods restart.

The package does not create an AWS account, RDS instance, or Kubernetes cluster.
Use the ones from your class or create them first.
You must fill in your real RDS endpoint and login before a live deployment.
Do not put real passwords or tokens in GitHub.

TaskFlow is a shared class demo. It has no login.
Use a private lab. Add login and HTTPS before using it as a public service.

## Files to download

[Download the complete ZIP](taskflow-complete.zip). It has both project folders and their READMEs.
[Download the application ZIP](taskflow-app.zip).
[Download the Kubernetes ZIP](taskflow-gitops.zip).
The ZIP files contain the same application and GitOps files.

Start with the complete ZIP if you are doing the full project.

## App preview

![TaskFlow desktop preview](preview/taskflow-desktop.png)
