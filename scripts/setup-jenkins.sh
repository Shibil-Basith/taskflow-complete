#!/usr/bin/env bash
# Run with sudo on the Ubuntu 24.04 tools EC2, not on a Kubernetes node.
set -euo pipefail
test "$(id -u)" -eq 0 || { echo 'Run: sudo bash scripts/setup-jenkins.sh'; exit 1; }
. /etc/os-release
test "$ID" = ubuntu && test "$VERSION_ID" = 24.04 || { echo 'Use Ubuntu 24.04 for this lab.'; exit 1; }
apt-get update
apt-get install -y ca-certificates curl gpg git fontconfig openjdk-21-jre docker.io
mkdir -p /etc/apt/keyrings
curl -fsSL https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key > /etc/apt/keyrings/jenkins-keyring.asc
echo 'deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/' > /etc/apt/sources.list.d/jenkins.list
curl -fsSL https://aquasecurity.github.io/trivy-repo/deb/public.key |
  gpg --dearmor --yes -o /etc/apt/keyrings/trivy.gpg
echo 'deb [signed-by=/etc/apt/keyrings/trivy.gpg] https://aquasecurity.github.io/trivy-repo/deb generic main' > /etc/apt/sources.list.d/trivy.list
apt-get update
apt-get install -y jenkins trivy
usermod -aG docker jenkins
systemctl enable --now docker jenkins
systemctl restart jenkins
trivy --version
echo 'Jenkins is ready on port 8080. Get its first password with:'
echo 'sudo cat /var/lib/jenkins/secrets/initialAdminPassword'
