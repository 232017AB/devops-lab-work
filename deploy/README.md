# Deploy on AWS EC2

The same `compose.yaml` that runs locally runs on EC2. Only the CORS origin changes (`.env`).

## 1. Launch the instance (EC2 console → Launch instance)
| Setting | Value |
| :--- | :--- |
| AMI | Ubuntu Server 24.04 LTS (x86_64) |
| Type | `t3.small` recommended (`t3.micro` works with the 4 GB swap the script adds, but builds slowly) |
| Storage | 20 GiB gp3 |
| Key pair | Optional: use **EC2 Instance Connect** from the console instead |
| User data (Advanced details) | Contents of [`ec2-user-data.sh`](ec2-user-data.sh) |

## 2. Security group (inbound)
| Port | Source | Purpose |
| :--- | :--- | :--- |
| 22 | My IP | SSH / Instance Connect |
| 4200 | 0.0.0.0/0 | Angular UI (nginx) |
| 5000 | 0.0.0.0/0 | Flask ML API (the browser calls it directly) |
| 8080 | 0.0.0.0/0 | PHP REST API |

> EC2 Instance Connect from the console connects from AWS's own IP range, so if you restrict port 22 to "My IP", use SSH from your PC instead, or temporarily allow the region's EC2 Instance Connect range.

## 3. Watch it come up (about 10–15 minutes on first boot)
```bash
sudo tail -f /var/log/early-warning-deploy.log     # ends with "DEPLOYED: http://<ip>:4200"
cd /opt/devops-lab-work && docker compose ps
```
Then open `http://<EC2_PUBLIC_IP>:4200` from any browser.

## 4. Configure with Ansible (on the instance)
```bash
sudo apt-get install -y ansible
sudo ansible-galaxy collection install community.docker
cd /opt/devops-lab-work
sudo ansible-playbook -i ansible/inventory.ini ansible/install_monitoring.yml   # run twice: 2nd run changed=0
```

## Costs / clean-up
Stop the instance when not recording; **terminate** it after grading to stop all charges.
A public IP changes after stop/start: rerun step 4 of the script (or edit `.env`) and `docker compose up -d`.
