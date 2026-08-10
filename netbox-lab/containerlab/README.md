# containerlab topology

Three virtual switches matching what NetBox says exists — same names, same management IPs, same cabling. This is what Ansible pushes to in Phase 6.

## Why SR Linux and not Aruba CX

The Aruba CX switch simulator is not freely available: you need an HPE Networking Support account to download the OVA, then vrnetlab to package it into a container image. SR Linux pulls straight from a public registry, needs no registration, and is light enough to run three nodes next to the NetBox stack.

The point of this phase is proving the pipeline — NetBox as inventory, Ansible reaching real devices, configuration derived from the source of truth. That works identically whichever NOS answers. Swapping to AOS-CX later means changing `kind` and `image` in the topology file; the node names, addressing, and cabling stay.

The Jinja2 templates in `../templates/aruba_cx/` remain Aruba — they target the hardware this lab models, not the simulator standing in for it.

## Prerequisites

- Docker (already running, since NetBox is up)
- containerlab — on Windows this runs inside WSL2

```bash
# inside WSL2
bash -c "$(curl -sL https://get.containerlab.dev)"
containerlab version
```

## Bring it up

```bash
cd netbox-lab/containerlab
sudo containerlab deploy -t netbox-lab.clab.yml
```

First run pulls the SR Linux image (roughly 2 GB), so give it time. When it finishes you get a table of nodes and their management addresses.

```bash
sudo containerlab inspect -t netbox-lab.clab.yml
```

Log into a node:

```bash
ssh admin@10.10.0.21      # password: NokiaSrl1!
```

Useful once you're in:

```
show interface brief
show network-instance default interface
info from running /interface
```

## Tear it down

```bash
sudo containerlab destroy -t netbox-lab.clab.yml --cleanup
```

`--cleanup` removes the generated lab directory too. Without it, config persists between runs, which is occasionally useful and occasionally confusing.

## Addressing

The management subnet is `10.10.0.0/24`, matching the `management` prefix in `../data/lab.yml`, and each node takes the address NetBox records as its primary IP:

| Node | Management IP |
|---|---|
| core-sw-01 | 10.10.0.11 |
| acc-sw-01 | 10.10.0.21 |
| acc-sw-02 | 10.10.0.22 |

That alignment is what lets the NetBox dynamic inventory work with no translation layer — Ansible asks NetBox for devices, gets these addresses back, and connects.

`python/tests/test_topology.py` compares this file against `data/lab.yml` on every CI run and fails if names, addresses, the management subnet, or the cabling drift apart.

## Interface naming

The lab models Aruba hardware, so `data/lab.yml` uses `1/1/25`. SR Linux calls that `ethernet-1/25`, and containerlab abbreviates it to `e1-25`. The translation lives in `netbox_lab.util.srl_interface` so the topology and NetBox can't quietly disagree about which ports are cabled.

## If it won't start

| Symptom | Cause | Fix |
|---|---|---|
| `permission denied` on the Docker socket | containerlab needs root | use `sudo` |
| Nodes stuck in `starting` | SR Linux takes 30–60s to boot | `docker logs clab-netbox-lab-acc-sw-01` |
| Subnet conflict on deploy | something else owns 10.10.0.0/24 | `docker network ls`, remove the stale network |
| WSL2 out of memory | three nodes plus NetBox | raise the limit in `%UserProfile%\.wslconfig` |
