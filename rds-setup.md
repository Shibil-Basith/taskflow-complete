# Set up RDS MySQL and starter data

[Back to the main guide](README.md)

We will connect from EC2 to RDS, create the `taskflow` database and `task` table,
and add three starter tasks. RDS keeps the data when the app pod is replaced.
We use the existing master user `admin`. We do not create a new database user.

## 1. Create or check the RDS instance

Use these settings in the AWS RDS console:

| Setting | Lab value |
| --- | --- |
| Engine | MySQL |
| Master username | `admin` |
| Master password | `PasswordOfRDS123` |
| Port | `3306` |
| Public access | No |
| VPC | The network your project EC2 and cluster can reach |

Wait for the instance to be Available. Copy its endpoint from **Connectivity & security**.
Use only the hostname, without `https://` or `:3306`.
Allow TCP 3306 in the RDS security group from the project EC2 and cluster node security groups.

## 2. Allow the lab connection without SSL

The app now connects without SSL/TLS. RDS must allow this too.

1. In RDS, open **Parameter groups**.
2. Create a custom DB parameter group with the same family as your MySQL version.
3. In that group, set `require_secure_transport` to `OFF` or `0`.
4. Attach this parameter group to the DB instance if it is not already attached.
5. Apply the change. If RDS shows a pending reboot for the group change, complete that reboot and wait for Available.

The parameter itself is dynamic. The important check is that the running instance uses `OFF`.
If the account was previously set to `REQUIRE SSL`, that account setting must also allow a non-SSL login.
See the [AWS transport setting](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/mysql-ssl-connections.require-ssl.html).

This is only for the private classroom lab. Database traffic is not encrypted.
Do not change kubeadm's internal cluster certificates.

## 3. Connect from EC2 with the MySQL client

The project EC2 server needs the MySQL client package, commonly `mysql-client` on Ubuntu.
Check it with `mysql --version`. Use the installation method from your training if needed.

From the `taskflow-app` folder on that EC2 server:

```bash
export RDS_HOST='YOUR_PRIVATE_RDS_ENDPOINT'
mysql --host="$RDS_HOST" --port=3306 --user=admin --password \
  --ssl-mode=DISABLED --get-server-public-key
```

Enter `PasswordOfRDS123` at the password prompt.
`--get-server-public-key` supports MySQL password authentication when TLS is off.
In the MySQL prompt, check the connection:

```sql
SELECT CURRENT_USER();
SHOW VARIABLES LIKE 'require_secure_transport';
SHOW SESSION STATUS LIKE 'Ssl_cipher';
exit;
```

The user should be `admin`, the transport setting should be `OFF`, and `Ssl_cipher` should be empty.

## 4. Create the table and starter tasks

The app repository includes [database/init.sql](database/init.sql).
It creates this table:

| Column | What it stores |
| --- | --- |
| `id` | Task number |
| `title` | Task text |
| `completed` | Whether the task is done |
| `created_at` | Time the task was added |

Run the file from the EC2 shell, not from inside the MySQL prompt:

```bash
mysql --host="$RDS_HOST" --port=3306 --user=admin --password \
  --ssl-mode=DISABLED --get-server-public-key < database/init.sql
```

Enter the RDS password when asked. The file adds three starter tasks with IDs 1, 2, and 3.
Running it again keeps existing rows with these IDs and does not create copies.

## 5. Check the table and data

```bash
mysql --host="$RDS_HOST" --port=3306 --user=admin --password \
  --ssl-mode=DISABLED --get-server-public-key taskflow
```

In MySQL:

```sql
SHOW TABLES;
SELECT id, title, completed, created_at FROM task ORDER BY id;
exit;
```

You should see the `task` table and the three starter tasks.

## 6. Update GitOps settings

In your GitOps repository, set `DB_HOST` in `configmap.yml` to the private RDS endpoint.
The other values are already set:

```yaml
DB_PORT: "3306"
DB_NAME: "taskflow"
```

The `secret.yml` file uses:

```yaml
DB_USER: "admin"
DB_PASSWORD: "PasswordOfRDS123"
```

There is no certificate file or `DB_SSL_CA` setting in this version.
Commit and push your endpoint change to the GitOps `main` branch.

The app's `init-db` container also creates the table if it is missing.
It does not add starter data. The SQL file above adds that data once during setup.

## If the connection fails

| Problem | Check |
| --- | --- |
| Connection times out | Endpoint, VPC route, and RDS security group port 3306 |
| Access denied | Username `admin` and the RDS master password |
| Error 3159 about insecure transport | The running parameter group still requires SSL |
| Unknown database | Run `database/init.sql` before deploying |
| Client does not know `--ssl-mode` | Use the MySQL client from the training, rather than a different client with other option names |

[Next: prepare the cluster and tools](README.md#follow-this-order) | [Jenkins guide](jenkins.md)
