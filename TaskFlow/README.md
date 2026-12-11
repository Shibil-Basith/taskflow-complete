# TaskFlow

TaskFlow is a small task app for a student DevOps project.
The application name is `taskflow`.
The Docker Hub image is `shibilbasith11/taskflow`.

You can add, edit, complete, search, and delete tasks in your browser.
The app uses Python and Flask. The real project saves data in **AWS RDS PostgreSQL**.
SQLite is only for local practice and tests.

This is a shared class demo. There is no login. Everyone who can open the app can change all tasks.
Use a private lab or port forwarding. Add login and HTTPS before using it as a public service.

## 1. The two repositories

| Repository | What it holds |
| --- | --- |
| [TaskFlow](https://github.com/Shibil-Basith/TaskFlow) | App code, tests, Dockerfile, Jenkinsfile, and SonarQube settings |
| [student-app-gitops](https://github.com/Shibil-Basith/student-app-gitops) | Plain Kubernetes YAML files and RDS settings |

The database stays in AWS RDS. There is no database pod in Kubernetes.

```text
Push app code to GitHub
  -> Jenkins tests and builds the image
  -> Trivy checks the image
  -> Jenkins pushes the image to Docker Hub
  -> Jenkins changes the image tag in the GitOps repository
  -> Argo CD reads that change
  -> Kubernetes runs TaskFlow
  -> TaskFlow saves tasks in AWS RDS PostgreSQL
```

## 2. Before you start

For local practice, install Python 3.12 or newer and Git.
For Docker, install Docker and start it.
For the full project, you also need:

- A Linux Jenkins agent with Git, Docker, and Trivy. The agent must be able to run Docker.
- Jenkins Pipeline, Git, and Credentials Binding plugins.
- A Docker Hub account with a `taskflow` repository.
- Your own copies of both GitHub repositories. You must be able to push to them.
- A working Kubernetes cluster and AWS RDS PostgreSQL database.
- The NGINX Ingress controller already running in that cluster.
- Argo CD already running if you use the GitOps flow. It reads the plain YAML folder.

This project does not create AWS accounts, RDS instances, or Kubernetes clusters.
Your teacher must provide these, or you must create them first.

## 3. Put the files in GitHub

Keep the two project folders in separate GitHub repositories.
If you already have clones, copy the new files into the right clone.
Copy hidden files such as `.dockerignore` too.
Do not copy a virtual environment, a local database, or a real `.env` file.

Before the first Jenkins run, push **both** updated repositories.
Jenkins needs the new GitOps Deployment with two image lines.

In your own project, change these lines near the top of `Jenkinsfile`:

```groovy
DOCKER_IMAGE = "YOUR_DOCKERHUB_USERNAME/taskflow"
GITOPS_REPO_URL = "https://github.com/YOUR_GITHUB_USERNAME/student-app-gitops.git"
```

Use the same Docker Hub username in both image lines in `base/deployment.yaml` in the other repository.
In the Argo CD web page, set the source to your GitOps repository, path `base`, and type `Directory`.
Keep the image name `taskflow` and the GitOps path `base/deployment.yaml`.

If you used the earlier ZIP, follow the update section in the GitOps README before pushing.
It lists the old files to remove. Copying new files over old files does not remove them.

## 4. Run locally on Windows

Open PowerShell in the TaskFlow folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:DATABASE_URL = "sqlite:///local.db"
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe app.py
```

Open [http://localhost:5000](http://localhost:5000).
Keep this terminal open. Press Ctrl+C to stop the app.
The local database file is `instance/local.db`. Do not upload it.

## 5. Run locally on Linux or macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
export DATABASE_URL='sqlite:///local.db'
python -m flask --app app init-db
python app.py
```

Open [http://localhost:5000](http://localhost:5000).

## 6. Use your RDS database

RDS must use **PostgreSQL**. MySQL needs different app code.
Use the database name that already exists in RDS.
The database user needs access to that database and permission to create the `task` table.
The setup command creates the table. It does not create an RDS instance, database, or user.

Run the app from a machine that can reach your private RDS endpoint.
Allow TCP port `5432` in the RDS security group from that machine or the cluster's network source.
For Kubernetes, that is normally the worker node security group, or the pod security group if your cluster uses one.
Keep RDS private. Do not open port 5432 to everyone.

In PowerShell, replace all example values:

```powershell
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
$env:DB_HOST = "YOUR_PRIVATE_RDS_ENDPOINT"
$env:DB_PORT = "5432"
$env:DB_NAME = "taskflow"
$env:DB_USER = "YOUR_RDS_USER"
$env:DB_PASSWORD = Read-Host "RDS password" -MaskInput
$env:DB_SSLMODE = "require"
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe app.py
```

`-MaskInput` needs PowerShell 7. On older PowerShell, set the value in a private terminal.
For Linux, set the same names with `export NAME='value'`.
For the password, use `read -rsp 'RDS password: ' DB_PASSWORD; echo; export DB_PASSWORD`.
Then run `python -m flask --app app init-db` and `python app.py`.

| Setting | Meaning |
| --- | --- |
| `DB_HOST` | RDS endpoint only. Do not add `https://`. |
| `DB_PORT` | PostgreSQL port, usually `5432` |
| `DB_NAME` | An existing database in RDS |
| `DB_USER` | Database user |
| `DB_PASSWORD` | Database password |
| `DB_SSLMODE` | `require` by default. Encrypts the connection. |
| `DB_SSLROOTCERT` | Path to an AWS CA file when using `verify-full` |
| `DATABASE_URL` | Optional full URL. Takes the place of host, port, name, user, and password. |

Separate `DB_*` values work with passwords that contain `@`, `/`, or `#`.
If you use a full URL, encode special characters in the username and password.
Example URL format: `postgresql+psycopg2://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require`.
Python does not load `.env.example` or `.env` by itself.

For a real service, use `verify-full` with the AWS CA file to check the server identity too.
See the [AWS RDS SSL guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html).

## 7. Run the tests

From this folder, with your virtual environment active:

```bash
python -m pytest -q --cov=app --cov-report=term-missing --cov-report=xml
```

Tests use temporary SQLite files. They do not use your real RDS database.
The tests check tasks, bad input, the web page, health checks, and saved data.
On Windows without an active environment, use `.\.venv\Scripts\python.exe` in place of `python`.

## 8. Build and run with Docker

Run the tests inside the test image:

```bash
docker build --target test -t taskflow-test .
docker build -t taskflow:local .
```

For RDS, copy `.env.example` to `.env` and fill in your real settings.
Do not add `DATABASE_URL` unless you want to use it instead of the separate settings.
Do not upload `.env`. Docker reads this file; Python itself does not.

```bash
docker run --rm --env-file .env taskflow:local python -m flask --app app init-db
docker run --rm --name taskflow -p 127.0.0.1:5000:5000 --env-file .env taskflow:local
```

Open [http://localhost:5000](http://localhost:5000).
The container must have a network route to RDS. A private endpoint will not work from an unrelated home network.

## 9. Set up Jenkins

In Jenkins, open **Manage Jenkins -> Credentials**.
Add these two credentials as **Username with password**:

| ID | Username | Password field |
| --- | --- | --- |
| `dockerhub-creds` | Docker Hub username | Docker Hub token with push access |
| `gitops-repo-creds` | GitHub username | GitHub token with Contents read and write access to the GitOps repository |

The GitHub token must be allowed by your repository rules.
If the app repository is private, also add a read credential for the Jenkins checkout.

Create a Jenkins **Pipeline** job:

1. Select **Pipeline script from SCM**.
2. Select **Git**.
3. Enter your TaskFlow repository URL.
4. Set the branch to `*/main`.
5. Set Script Path to `Jenkinsfile`.
6. Save and select **Build Now**.

For a normal Pipeline job, enable **GitHub hook trigger for GITScm polling**.
In the TaskFlow GitHub repository, add a webhook to `https://YOUR_JENKINS_HOST/github-webhook/`.
Choose the push event. GitHub must be able to reach Jenkins.
You can use Build Now if a webhook is not ready.

Jenkins runs these steps:

1. Read the app code.
2. Run the Python tests in Docker.
3. Build the app image.
4. Run Trivy. A fixed HIGH or CRITICAL issue stops the build.
5. Push the image only after the scan passes.
6. Update both `taskflow` image lines in the GitOps Deployment.
7. Push that GitOps change to GitHub.

The existing scan uses `--ignore-unfixed`. Findings without a fix do not stop this lab pipeline.
If a scan fails, update the base image or packages and build again.

An image tag looks like `12-a1b2c3d`: the Jenkins build number and short Git commit ID.
Jenkins does not push `latest`. Do not deploy the sample `latest` tag before the first successful build.
Jenkins does not need your RDS password or Kubernetes access.

## 10. Check with SonarQube

This is a manual step, as in the original project. It is not a Jenkins stage.
Install SonarScanner and have a running SonarQube server first.
Run the tests with coverage, then run:

```bash
export SONAR_TOKEN='YOUR_SONARQUBE_TOKEN'
sonar-scanner -Dsonar.host.url=http://YOUR_SONARQUBE_HOST:9000
unset SONAR_TOKEN
```

On PowerShell, use `$env:SONAR_TOKEN` and `Remove-Item Env:SONAR_TOKEN`.
Open SonarQube and check project `taskflow` and its Quality Gate.
Keep the token out of Git.

## 11. Deploy to Kubernetes

After Jenkins pushes the image and updates GitOps, follow the README in `student-app-gitops`.
That README explains the RDS Secret, plain YAML deployment, Argo CD Directory setup, and NGINX Ingress.

## 12. API routes

| Method and path | Use |
| --- | --- |
| `GET /` | Open the web app |
| `GET /healthz` | Check that the app is running |
| `GET /readyz` | Check that the database and task table are ready |
| `GET /tasks` | Read all tasks, newest first |
| `POST /tasks` | Add a task, for example `{"title":"Learn Docker"}` |
| `PATCH /tasks/1` | Edit a task, for example `{"completed":true}` |
| `DELETE /tasks/1` | Delete a task |
| `GET /metrics` | Prometheus metrics |

Use `Content-Type: application/json` for POST and PATCH.
Titles must have 1 to 200 characters. `completed` must be `true` or `false`.
An unknown task returns 404. A database problem returns 503.
The request counter is `taskflow_http_requests_total`.

## 13. Common problems

| Problem | What to do |
| --- | --- |
| Database is not ready | Check the RDS endpoint, DB name, user, password, and network. Run `init-db`. |
| App still uses SQLite | Clear `DATABASE_URL` before using separate RDS settings. |
| Port 5000 is busy | Stop the other app or use a different local port. |
| Jenkins cannot use Docker | Check the Linux agent's Docker access. |
| GitOps update fails | Check the GitHub token and branch rules. Push the updated GitOps files first. |
| Jenkins says two image lines were not found | Use the supplied Deployment with the app container and `init-db` container. |
| Trivy fails | Read its output. Update the affected package or base image. |

## 14. Files and small DevOps changes

`app.py` holds the API and database model. `templates/` and `static/` hold the web page.
`tests/` holds the automated tests. `requirements-dev.txt` adds test tools.

The Dockerfile now includes the page files and a test stage.
Each pod uses one Gunicorn worker so its Prometheus counter stays correct. Kubernetes still runs three pods.
Jenkins keeps the same build, scan, push, and GitOps flow. It now uses `taskflow`, runs tests, and updates both image lines.
It uses a temporary password helper so the GitHub token is not saved in the clone URL.
SonarQube uses the TaskFlow name and can read test coverage.
The existing `task` table and columns stay the same. Future schema changes need database migrations.
