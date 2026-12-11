# TaskFlow DevOps changes

The package was built from the main branches of these two repositories:

- [TaskFlow](https://github.com/Shibil-Basith/TaskFlow)
- [student-app-gitops](https://github.com/Shibil-Basith/student-app-gitops)

Source commits:

- TaskFlow: `142c5c7df5c3d39eadcf33621ca8f890d2bf1e8f`
- student-app-gitops: `1bb628ca7ebae08a013e0281c0b8b405647f8c13`

## Application repository

The app now has a browser page and the original task API routes.
It still uses the original `task` table and columns.
There is no schema rename or database replacement.

| Existing file | Why it changed |
| --- | --- |
| `Dockerfile` | Copy the web page files. Add a test stage. Use one Gunicorn worker per pod so Prometheus counters stay correct. Keep the app as a non-root user on port 5000. |
| `Jenkinsfile` | Use `shibilbasith11/taskflow` and the supplied GitOps URL. Run tests. Update both image lines. Keep the GitHub token out of the clone URL. |
| `.dockerignore` | Keep local databases, credentials, and coverage files out of the image build context. |
| `sonar-project.properties` | Use the TaskFlow name and read the coverage file. SonarQube stays a manual step. |
| `requirements.txt` | Update direct packages and move test tools to requirements-dev.txt. |
| `app.py` | Serve the page, validate input, use safe RDS settings, and provide the init-db command. |
| `tests/test_app.py` | Test the app, input checks, health checks, and saved data. |
| `README.md` | Add full student steps in simple English. |

New app files: `templates/index.html`, `static/app.js`, `static/style.css`,
`static/favicon.svg`, `requirements-dev.txt`, `.env.example`, and `.gitignore`.

The Jenkins flow is still checkout, build, scan, push, and update GitOps.
A test stage was added before the app image build.
The original Trivy severity rule and `--ignore-unfixed` option stay in place.
Jenkins still has no Kubernetes or RDS credentials.

## Kubernetes repository

| Existing file | Why it changed |
| --- | --- |
| `base/deployment.yaml` | Add an init-db container with the same image, ConfigMap, and database Secret. It creates the task table before the app starts. |
| `base/configmap.yaml` | Remove AUTO_CREATE_DB because table setup now has its own command. |
| `base/secret.yaml` | Move the placeholder example to examples/secret.yaml, outside the folder Argo CD reads. |
| `base/kustomization.yaml` | Remove it. The project now uses plain YAML only. |
| `base/namespace.yaml` | Remove it. Create the namespace with the command in the README. |
| `base/servicemonitor.yaml` | Remove it. There is no monitoring resource or operator requirement. |
| `argocd/application.yaml` | Remove it. Set up Argo CD from its web page with source type Directory. |
| `README.md` | Add the complete student steps in simple English. |

A `.gitignore` was added for local secret files.

These original files are unchanged, byte for byte:

- `base/ingress.yaml`
- `base/service.yaml`

Three app replicas, the Service port, health routes, and the NGINX Ingress settings stay in place.
There are exactly five plain YAML files for Deployment, Service, ConfigMap, Secret example, and Ingress.
There are no ServiceAccount or RBAC files. The existing NGINX Ingress controller is used.
The READMEs explain manual apply and Argo CD Directory setup without Kustomize.
The example RDS endpoint and sample image tag still need your real project values.
Both image lines must use the same real tag before deployment.
