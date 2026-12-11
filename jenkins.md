# Build TaskFlow on the Jenkins server

[Back to the main guide](README.md)

We will run the build on the Jenkins server itself. We will not add another build agent.
Jenkins will test the app, build an image, scan it with Trivy, push it to Docker Hub,
and update the image tag in the GitOps repository.

## 1. Prepare the server

Use a normal Jenkins service with the Linux user named `jenkins`.

These packages must also be installed on this server. Package installation commands are not repeated here.

| Package or tool | Why it is needed |
| --- | --- |
| Java 21 or a supported newer Java | Runs Jenkins |
| Git | Checks out the app and pushes GitOps changes |
| Docker CLI and Docker Engine | Builds, tests, and pushes the image |
| Trivy | Scans the built image |
| curl, CA certificates, and fontconfig | Download the Jenkins repository key and support Jenkins |
| Bash, sed, grep, and coreutils | Run the pipeline's shell commands |

Python tests run inside Docker, so this pipeline does not need a separate Python installation for the `jenkins` user.
If SonarQube is on this same EC2 server, make sure the server has enough memory for both tools and image builds.

## 2. Install Jenkins LTS

Make sure the Java and other packages listed above are already installed.
On the Ubuntu Jenkins EC2 server, install Jenkins itself:

```bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo curl -fsSL https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key \
  -o /etc/apt/keyrings/jenkins-keyring.asc
echo 'deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/' \
  | sudo tee /etc/apt/sources.list.d/jenkins.list
sudo apt-get update
sudo apt-get install -y jenkins
sudo systemctl enable --now jenkins
```

The package creates the `jenkins` Linux user. Check the service with `sudo systemctl status jenkins`.
See the [official Jenkins Linux guide](https://www.jenkins.io/doc/book/installing/linux/) if your class uses a different operating system.

## 3. Give the Jenkins user Docker access

For the normal root-owned Docker service used in this Ubuntu lab:

```bash
sudo systemctl enable --now docker
sudo usermod -aG docker jenkins
sudo systemctl restart jenkins
sudo -u jenkins -H docker version
sudo -u jenkins -H trivy --version
sudo -u jenkins -H git --version
```

The Docker command should show both Client and Server information.
Docker access gives Jenkins powerful access to this machine. Keep it as a trusted class server.

If Docker still says permission denied, check the socket:

```bash
sudo stat -c '%U %G %a' /var/run/docker.sock
```

For this root-owned Docker setup, the expected owner, group, and mode are `root docker 660`.
If they are wrong, correct them and restart Jenkins:

```bash
sudo chown root:docker /var/run/docker.sock
sudo chmod 660 /var/run/docker.sock
sudo systemctl restart jenkins
```

Create the workspace and Trivy cache with the right owner if needed:

```bash
sudo install -d -o jenkins -g jenkins -m 0755 /var/lib/jenkins/workspace
sudo install -d -o jenkins -g jenkins -m 0700 /var/lib/jenkins/.cache/trivy
```

Keep the normal `/var/lib/jenkins` home and workspace paths for this lab.

## 4. Open Jenkins and enable local builds

Open `http://JENKINS_EC2_PUBLIC_IP:8080` from your allowed IP.
For a new Jenkins server, get its first password:

```bash
sudo cat /var/lib/jenkins/secrets/initialAdminPassword
```

Unlock Jenkins, install the suggested plugins, and create your admin account.
Check that **Pipeline**, **Git**, **GitHub**, and **Credentials Binding** are installed.

In **Manage Jenkins -> Nodes -> Built-In Node -> Configure**:

1. Set the number of executors to `1`.
2. Keep the node available for builds and save.

The Jenkinsfile uses `agent { label 'built-in' }`.
This matches the built-in node on a current Jenkins server.
Running builds on the controller is a class shortcut; use trusted code in this lab.

## 5. Set your values in Jenkinsfile

Edit these fields in the **application repository** before the first build:

```groovy
DOCKERHUB_USERNAME = "YOUR_DOCKERHUB_USERNAME"
IMAGE_NAME = "taskflow"
GITOPS_REPO_URL = "https://github.com/YOUR_USERNAME/student-app-gitops.git"
GITOPS_BRANCH = "main"
DOCKERHUB_CREDENTIALS_ID = "dockerhub-creds"
GITOPS_CREDENTIALS_ID = "gitops-repo-creds"
```

Create a public Docker Hub repository named `taskflow` in your account.
In GitOps `deployment.yml`, change the username in both image lines to your Docker Hub username.
Keep the initial `build-required` tag. Jenkins replaces it on the first build.
Commit and push your changes in both repositories.

## 6. Add Jenkins credentials

In **Manage Jenkins -> Credentials**, add two **Username with password** credentials:

| ID | Username field | Password field |
| --- | --- | --- |
| `dockerhub-creds` | Your Docker Hub username | Docker Hub token with push access |
| `gitops-repo-creds` | Your GitHub username | GitHub token with Contents read/write access to your GitOps repo |

The IDs must match Jenkinsfile. Do not put the real tokens in that file.
Repository rules must allow the GitHub token to push to `main`.

## 7. Create the pipeline job

1. Select **New Item -> Pipeline**. Name it `taskflow`.
2. Choose **Pipeline script from SCM**.
3. Select **Git** and enter your application repository URL.
4. Set the branch to `*/main`.
5. Set Script Path to `Jenkinsfile`.
6. Save and choose **Build Now**.

Use the application repository here, not the GitOps repository.
The five GitOps files are deployment files; they do not contain the app Dockerfile.

## 8. Check the build

The pipeline runs these stages:

1. Check out the application.
2. Run tests in Docker.
3. Build the app image.
4. Scan that image with Trivy.
5. Push it to your Docker Hub account.
6. Update both image lines in GitOps `deployment.yml` and push a commit.

Tags use the Jenkins build number: `v1`, `v2`, `v3`, and so on.
A failed job can leave a gap. Do not reset the job counter or reuse an old image tag.
Trivy blocks fixable HIGH and CRITICAL findings. The lab keeps `--ignore-unfixed` for findings without a fix.
Fix a blocking issue before building again.

Check Docker Hub for the tag and GitHub for the GitOps image-change commit.
Wait for a successful build before creating the Argo CD app.
Jenkins does not need your RDS password or Kubernetes credentials.

## 9. Optional: add a GitHub webhook

You can use **Build Now** for every class build. A webhook is optional.
If you want automatic builds, enable **GitHub hook trigger for GITScm polling** on the job.
In the application GitHub repo, add a push webhook with content type `application/json`
and payload URL `http://JENKINS_EC2_PUBLIC_IP:8080/github-webhook/`.
GitHub must be able to reach that port. Check Recent Deliveries in GitHub.
Use trusted HTTPS for a lasting public Jenkins server.

[Next: deploy with Argo CD](kubernetes.md) | [Back to the main guide](README.md)
