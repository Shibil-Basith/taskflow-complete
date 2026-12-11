#!/usr/bin/env bash
# Run with sudo on each NEW Ubuntu 24.04 cluster node.
set -euo pipefail
test "$(id -u)" -eq 0 || { echo 'Run: sudo bash scripts/setup-kubeadm-node.sh'; exit 1; }
. /etc/os-release
test "$ID" = ubuntu && test "$VERSION_ID" = 24.04 || { echo 'Use Ubuntu 24.04 for this lab.'; exit 1; }
KUBE_MINOR=v1.35
swapoff -a
sed -ri '/\sswap\s/s/^([^#])/#\1/' /etc/fstab
printf 'overlay\nbr_netfilter\n' > /etc/modules-load.d/taskflow-k8s.conf
modprobe overlay
modprobe br_netfilter
cat > /etc/sysctl.d/99-taskflow-k8s.conf <<'SYSCTL'
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward = 1
SYSCTL
sysctl --system
apt-get update
apt-get install -y ca-certificates curl gpg containerd
mkdir -p /etc/containerd
containerd config default > /etc/containerd/config.toml
sed -i 's/SystemdCgroup = false/SystemdCgroup = true/' /etc/containerd/config.toml
grep -Eq 'SystemdCgroup[[:space:]]*=[[:space:]]*true' /etc/containerd/config.toml
systemctl enable --now containerd
systemctl restart containerd
mkdir -p /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/${KUBE_MINOR}/deb/Release.key" |
  gpg --dearmor --yes -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/${KUBE_MINOR}/deb/ /" > /etc/apt/sources.list.d/kubernetes.list
apt-get update
apt-get install -y kubelet kubeadm kubectl
apt-mark hold kubelet kubeadm kubectl
systemctl enable kubelet
echo 'Node ready for kubeadm init (control plane) or kubeadm join (worker).'
