# TaskFlow test results

Checked on 11 December 2026.

## Passed

- 20 automated backend tests passed.
- Backend test coverage was 98% of statements.
- JavaScript syntax check passed.
- Python package check found no broken requirements.
- The real web app was tested in headless Google Chrome.
- Browser checks passed for adding, editing, completing, deleting, searching, and filtering tasks.
- Canceling a delete kept the task.
- Tasks stayed after a page reload.
- Backend tests also checked that tasks stayed when a new app instance opened the same database.
- Text that looks like HTML was shown safely as text.
- Desktop layout at 1440 pixels and phone layout at 390 pixels worked.
- The phone page had no horizontal overflow.
- Escape closed the edit dialog.
- An injected database error showed a clear message and kept loaded tasks visible.
- No browser script or console errors occurred during normal use.
- The revised repository has exactly five plain YAML files: Deployment, Service, ConfigMap, Secret example, and NGINX Ingress.
- YAML parsing and local checks passed for the app, Service selectors, Ingress backend, namespace settings, and health routes.
- The four files in the deployable base folder contain no Secret placeholders. The Secret example is outside that folder.
- There are no Kustomize, ServiceAccount, RBAC, ServiceMonitor, or Argo CD Application manifests.
- All three Jenkins shell blocks passed Bash syntax checks after Groovy string escapes were handled.
- The exact Jenkins image edit was run on a temporary Deployment file. It changed both image lines and left all other text alone.
- The original Service and NGINX Ingress files are unchanged, byte for byte. See DEVOPS-CHANGES.md.
- All ZIP entries were checked for corruption and the packaged app tests were run after extraction.

## Test setup

Backend tests used Python 3.14.6 on Windows and temporary SQLite databases.
Browser tests used the actual Flask API and a temporary SQLite database.
The Dockerfile uses Python 3.12 on Linux.
The revised plain YAML was parsed and checked locally with PyYAML. It was not checked against a live API server.

## Needs your live environment

There was no Docker daemon, Jenkins server, Kubernetes cluster, SonarQube server,
or RDS login available for this work.
Docker builds, Trivy scans, SonarQube scans, Jenkins jobs, and live cluster deployment were not run here.
The PostgreSQL table lock and RDS SSL connection still need a live PostgreSQL check.
SQLite tests do not prove that your AWS network or database login works.

Follow the two READMEs to complete those checks in your class environment.
No AWS resources were created. The original TaskFlow and student-app-gitops repositories were not changed.
This complete starter package is published separately at https://github.com/Shibil-Basith/taskflow-complete.

The preview pictures show sample tasks in a local test database. They are not pictures of a live AWS deployment.
