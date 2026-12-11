# Monitor TaskFlow with Prometheus and Grafana

[Back to the main guide](README.md)

We will install `kube-prometheus-stack` with Helm.
Prometheus collects metrics. Grafana shows those metrics in charts.
This lets us check the cluster and see requests reaching TaskFlow.

## 1. Check the starting point

Run these steps after TaskFlow is Healthy in Argo CD.
Use the control plane, where `kubectl` and Helm already work.
The single worker must have enough memory for the app and monitoring stack.

## 2. Use values.yml

The app repository includes [values.yml](values.yml).
It tells Prometheus to find ready TaskFlow endpoints in namespace `taskflow` and read `/metrics`.
There is no extra TaskFlow ServiceMonitor manifest in the GitOps repository.

The file contains:

```yaml
# Helm values for the monitoring.md steps. No TaskFlow ServiceMonitor is needed.
prometheus:
  prometheusSpec:
    additionalScrapeConfigs:
      - job_name: taskflow
        metrics_path: /metrics
        kubernetes_sd_configs:
          - role: endpoints
            namespaces:
              names: [taskflow]
        relabel_configs:
          - source_labels: [__meta_kubernetes_service_name]
            action: keep
            regex: taskflow
          - source_labels: [__meta_kubernetes_endpoint_port_name]
            action: keep
            regex: http
          - source_labels: [__meta_kubernetes_endpoint_ready]
            action: keep
            regex: "true"
          - source_labels: [__meta_kubernetes_namespace]
            target_label: namespace
          - source_labels: [__meta_kubernetes_pod_name]
            target_label: pod
```

These are Helm settings, not another app Deployment or Secret.
The monitoring chart installs its own internal resources.

## 3. Install the stack

On the control plane, clone your app repository if it is not already there:

```bash
git clone https://github.com/YOUR_USERNAME/taskflow-complete.git taskflow-app
cd taskflow-app
```

If the folder is already there, enter it and run `git pull --ff-only origin main` instead.
Then install the stack with the supplied values:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --version 96.0.0 --namespace monitoring --create-namespace \
  -f values.yml --wait --timeout 15m
kubectl get pods -n monitoring
```

Wait for the pods to become Ready.
This lab uses the chart's default temporary storage. Metrics may be lost when its pods are replaced.
RDS app data is separate and stays in RDS.

## 4. Open Prometheus and Grafana

Run these on the control plane in two separate terminals:

```bash
kubectl -n monitoring port-forward svc/kube-prometheus-stack-prometheus 9090:9090
```

```bash
kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80
```

Keep both commands running. On your laptop, open an SSH tunnel:

```bash
ssh -i YOUR_KEY.pem -L 9090:127.0.0.1:9090 -L 3000:127.0.0.1:3000 ubuntu@CONTROL_PLANE_PUBLIC_IP
```

Open `http://localhost:9090` for Prometheus and `http://localhost:3000` for Grafana.

## 5. Check TaskFlow in Prometheus

Open the Prometheus Targets page. Find the job named `taskflow`.
It should have one UP target for the one app replica.
Use this query to check it:

```promql
up{job="taskflow"}
```

Open the TaskFlow app, refresh it, and change some tasks.
Wait for a few scrapes, then run:

```promql
sum(rate(taskflow_http_requests_total[5m]))
```

This shows the recent request rate. Health checks also make requests.

## 6. Open a Grafana dashboard

The Grafana username is `admin`. Get its generated password on the control plane:

```bash
kubectl -n monitoring get secret kube-prometheus-stack-grafana \
  -o jsonpath='{.data.admin-password}' | base64 --decode
echo
```

Log in and open the included Kubernetes dashboards to see node and pod information.
To make a TaskFlow panel:

1. Create a new dashboard and add a visualization.
2. Choose the Prometheus data source installed by the chart.
3. Use the request-rate query above.
4. Name the panel `TaskFlow requests` and save the dashboard.

## If no app metrics appear

1. Check that the TaskFlow pod is Ready.
2. Check that the Service is named `taskflow` and its port is named `http`.
3. Make sure Helm was run with `-f values.yml`.
4. Wait for a few scrapes and refresh the Targets page.

```bash
kubectl get pods,svc -n taskflow
kubectl get pods -n monitoring
helm status kube-prometheus-stack -n monitoring
```

More information: [kube-prometheus-stack chart](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack).

[Finish: project evidence and extra improvements](README.md#what-to-show-at-the-end) | [Back to the main guide](README.md)
