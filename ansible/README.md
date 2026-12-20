# Ansible: monitoring tools in every container

`inventory.ini` targets the three running Compose containers through the
`community.docker.docker` connection plugin (`docker exec`), so the control node
is the Docker host itself (the EC2 instance, or a laptop running Docker).

`install_monitoring.yml` installs and checks **htop, curl and net-tools** in
Debian-based (`ml-service`, `backend-php`) and Alpine-based (`frontend`) images.
It uses `raw` tasks, so the containers don't need Python. The playbook probes
first and installs only what is missing: run 1 shows `changed=1` per container,
and run 2 shows `changed=0`.

## Run on the EC2 host (Ubuntu)

```bash
# installed by deploy/aws/user-data.sh; otherwise:
pipx install --include-deps ansible-core && ansible-galaxy collection install community.docker
cd ~/Asteroid-Classification/ansible
ansible-playbook -i inventory.ini install_monitoring.yml        # run 1: installs
ansible-playbook -i inventory.ini install_monitoring.yml        # run 2: changed=0 (idempotent)
```

## Run from Windows / macOS (containerised control node)

```bash
docker build -t asteroid-ansible-control -f ansible/Dockerfile.control-node ansible
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/ansible:/ansible" asteroid-ansible-control
```

Captured output: [`logs/run1.txt`](logs/run1.txt) (first run) and
[`logs/run2.txt`](logs/run2.txt) (idempotent re-run).

> Containers are disposable: tools installed by the playbook disappear when a container is recreated
> (`docker compose up --force-recreate`, a new deployment). Re-run the playbook after each deployment.
