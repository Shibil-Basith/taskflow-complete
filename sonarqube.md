# Scan TaskFlow manually with SonarQube

[Back to the main guide](README.md)

We will scan the source code before running the Jenkins pipeline.
SonarQube helps us find code problems and security issues. This is the manual SAST step.
Jenkins will not run SonarQube in this project.

## 1. Prepare the EC2 server

Use your project EC2 server. It needs Git, Docker, Python 3, and Python virtual environment support.
Install these packages using your training notes if they are missing.
Clone your own copies of both repositories:

```bash
git clone https://github.com/YOUR_USERNAME/taskflow-complete.git taskflow-app
git clone https://github.com/YOUR_USERNAME/student-app-gitops.git student-app-gitops
cd taskflow-app
```

Keep the two folders separate. Replace `YOUR_USERNAME` with your GitHub account.

## 2. Run the app tests

These tests use temporary SQLite files. RDS is not needed for this step.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q --cov=app --cov-report=xml
```

The tests should pass. The command also creates `coverage.xml` for SonarQube.

## 3. Open a SonarQube server

If your class already has SonarQube, use that server and skip the Docker command below.
For a short lab, you can run SonarQube on this EC2 server with Docker:

```bash
printf 'vm.max_map_count=524288\nfs.file-max=131072\n' | sudo tee /etc/sysctl.d/99-sonarqube.conf
sudo sysctl --system
sudo docker run -d --name sonarqube --restart unless-stopped \
  -p 127.0.0.1:9000:9000 \
  --ulimit nofile=131072:131072 --ulimit nproc=8192:8192 \
  -v sonarqube-data:/opt/sonarqube/data \
  -v sonarqube-extensions:/opt/sonarqube/extensions \
  -v sonarqube-logs:/opt/sonarqube/logs sonarqube:community
sudo docker logs -f sonarqube
```

Wait for SonarQube to start. Press Ctrl+C to stop watching logs; the container keeps running.
This short lab uses SonarQube's embedded database.

From your laptop, open an SSH tunnel:

```bash
ssh -i YOUR_KEY.pem -L 9000:127.0.0.1:9000 ubuntu@PROJECT_EC2_PUBLIC_IP
```

Keep this terminal open. Visit `http://localhost:9000` in your laptop browser.
For a new server, log in with `admin` / `admin` and change the password when asked.

## 4. Create a project and token

1. Create a local project in SonarQube.
2. Set its project key to `taskflow`.
3. Choose manual analysis and create an analysis token.
4. Keep the token private. Do not put it in GitHub.

The app already has `sonar-project.properties` with the TaskFlow settings.

## 5. Run the scan yourself

On the project EC2 server, inside `taskflow-app`:

```bash
read -rsp 'SonarQube token: ' SONAR_TOKEN
echo
sudo docker run --rm --network host \
  -e SONAR_HOST_URL=http://127.0.0.1:9000 \
  -e SONAR_TOKEN="$SONAR_TOKEN" \
  -v "$PWD:/usr/src" sonarsource/sonar-scanner-cli:latest
unset SONAR_TOKEN
```

If you use a separate class SonarQube server, replace `SONAR_HOST_URL` with its address.

## 6. Check the result

Open the `taskflow` project in SonarQube. Read the Issues, Security Hotspots, and Quality Gate result.
Fix the problems you find, run the tests, and scan again.
Commit and push your app changes after checking them.
Keep a screenshot of the final scan result, without the token.

More information: [SonarQube Community Build](https://docs.sonarsource.com/sonarqube-community-build/try-out-sonarqube).

[Next: set up RDS](rds-setup.md) | [Back to the main guide](README.md)
