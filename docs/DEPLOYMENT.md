# Private GitHub publishing and public demo deployment

## Recommended recruiter demo

For a future full-stack demo, start with one 4 GiB DigitalOcean Basic Droplet running the tested Compose stack and Caddy as the HTTPS reverse proxy. The published price for the regular 4 GiB, 2 vCPU bundle is USD 24 per month before backups, taxes, and domain costs. Confirm regional pricing before ordering. A domain you control can provide a recruiter-friendly URL such as `https://shipscale.yourdomain.com`. [DigitalOcean Droplet pricing](https://www.digitalocean.com/pricing/droplets) · [Caddy HTTPS setup](https://caddyserver.com/docs/quick-starts/reverse-proxy)

1. After provisioning approval, use a patched Linux VM, SSH keys, a firewall, and a DNS record for the demo hostname. Allow public HTTP and HTTPS for Caddy. Restrict SSH to your management network or source IP.
2. Deploy the reviewed commit via a repository-scoped, read-only deploy key or a verified build artifact. Set independent random secrets on the host, enable `SECURE_COOKIES=true`, and set `CORS_ORIGINS` to the HTTPS demo origin. Keep port 8080 loopback-only. Keep PostgreSQL, Redis, RabbitMQ, and monitoring ports private.
3. Publish the customer demo through Caddy. Restrict `/admin`, `/api/v1/admin`, their subpaths, and the API documentation routes to an operator IP allowlist or VPN. Share screenshots or a walkthrough of the admin UI. Enforce per-client signup and authentication limits at the outer proxy or trusted edge, and verify that one user cannot exhaust another user's rate bucket. Use fictional data, disposable demo accounts, and a reset schedule.
4. Verify HTTPS, forwarding and rate limits, secure refresh cookies, owner-only order access, simulated checkout, resource headroom under load, and a full backup restore. Share the tested HTTPS URL after those checks pass.

The single-host demo has one failure domain. Keep monitoring optional on this size and budget for downloads, backups, restores, and patching. Cloud provisioning and public exposure require separate approval.

## AWS option for later

Start with a single Amazon EC2 Linux instance and a 25 GB gp3 EBS volume. A t3.medium has two vCPUs and 4 GiB of RAM. Run the core containers first and keep monitoring optional on this size. For 730 hours in US East (N. Virginia), an illustrative estimate is about USD 36 per month for compute (USD 30.37), 25 GB of gp3 storage (USD 2.00), and one public IPv4 address (USD 3.65). Snapshots, CloudWatch logs, domain registration, taxes, data transfer and excess CPU credits are excluded. Check the selected region and current rates before provisioning. [T3 instance pricing](https://aws.amazon.com/ec2/instance-types/t3/) · [EBS pricing](https://aws.amazon.com/ebs/pricing/) · [VPC pricing](https://aws.amazon.com/vpc/pricing/) · [AWS Pricing Calculator](https://calculator.aws/)

1. After approval, provision an EC2 instance with encrypted EBS, a restricted IAM instance profile, a budget, and an SSM session. Permit inbound TCP 443 to the TLS gateway and TCP 80 only if your certificate setup requires it. Keep PostgreSQL, Redis, RabbitMQ, Grafana and the raw API private.
2. Install Docker Engine and the Compose v2 plugin on the instance, then retrieve the approved commit from a private repository or approved artifact. In the release directory, copy `.env.example` to `.env`. Set fresh random alphanumeric secrets, `SECURE_COOKIES=true`, and `CORS_ORIGINS=https://your-hostname`. Restrict access to the environment file.
3. Keep the Compose frontend bound to the EC2 host loopback on port 8080. Configure a host TLS reverse proxy forwarding to it. Preserve Host and use a valid certificate. For internet deployments with a proxy or load balancer, configure the gateway and IP-level rate limiting for only your trusted proxy chain. The bundled gateway currently sees the loopback reverse proxy as the client in that topology, so configure the outer gateway to apply per-client limits.
4. Run `docker compose up --build -d --wait`. Create the admin with `docker compose exec backend python -m app.seed --admin-only --admin EMAIL`. Seed only fictional data for public demonstration. Verify the public HTTPS URL, secure refresh cookie, readiness, store checkout and administrator gate before sharing it.
5. Enable automatic encrypted backups, document restoration, and send application and system logs to CloudWatch with a bounded retention period. Use S3 for backups or user-uploaded assets when those features are introduced. Monitor free storage, memory and CPU credits before enabling Grafana. Deploy updated releases after tests and keep a verified rollback artifact and database backup.

The single EC2 host and database volume have one failure domain. For availability, use a public ALB with private ECS tasks, an RDS PostgreSQL instance, ElastiCache for Redis-compatible caching, and a private AMQP broker such as Amazon MQ for RabbitMQ. Store secrets in Secrets Manager and run one migration task before rolling app tasks. Use per-service security groups, CloudWatch metrics and logs, and database backups. That topology adds independent cost and operational overhead. [Amazon ECS networking](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html) · [Amazon RDS in a VPC](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.WorkingWithRDSInstanceinaVPC.html)

## GitHub publishing

Check that Git is using your `SOUMYA3657` account. Review `git status --short`, `git log --oneline`, and the secret-scan result in the audit. For a fresh setup, create an empty **private** repository named `ShipScale` under the account. Skip the README, license, and .gitignore options because this project already supplies them.

```powershell
git remote add origin https://github.com/SOUMYA3657/ShipScale.git
git push -u origin main
```

Use the remote setup command only if `origin` is missing. Confirm the matching commit and successful jobs on [Actions](https://github.com/SOUMYA3657/ShipScale/actions). Keep the repository private and invite a reviewer to the code separately when appropriate. The public demo can run from a private checkout or verified build artifact.
