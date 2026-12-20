#!/usr/bin/env bash
# Optional: provision everything with the AWS CLI instead of the console.
# Prereqs: aws CLI v2 configured (aws configure), region with Ubuntu 24.04.
# Usage:  bash deploy/aws/provision-ec2.sh
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"
NAME="asteroid-pha"
KEY_NAME="${NAME}-key"
INSTANCE_TYPE="${INSTANCE_TYPE:-t3.small}"   # 2 vCPU / 2 GiB; t3.micro works with the swap file but builds slowly
MY_IP="$(curl -s https://checkip.amazonaws.com)/32"

echo "Region $REGION, SSH allowed only from $MY_IP"

# 1) key pair (private key saved locally, chmod 400)
if [ ! -f "${KEY_NAME}.pem" ]; then
  aws ec2 create-key-pair --region "$REGION" --key-name "$KEY_NAME" --key-type ed25519 \
    --query KeyMaterial --output text > "${KEY_NAME}.pem"
  chmod 400 "${KEY_NAME}.pem"
fi

# 2) least-privilege security group: 22 from your IP only, 80/443 public
VPC_ID=$(aws ec2 describe-vpcs --region "$REGION" --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)
SG_ID=$(aws ec2 create-security-group --region "$REGION" --group-name "${NAME}-sg" \
  --description "Asteroid PHA: SSH from admin IP, HTTP/HTTPS public" --vpc-id "$VPC_ID" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --region "$REGION" --group-id "$SG_ID" --ip-permissions \
  "IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=${MY_IP},Description=admin-ssh}]" \
  "IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0,Description=http}]" \
  "IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0,Description=https}]"
# Port 8080 (direct PHP API / CORS demo) is intentionally NOT opened. To open it:
# aws ec2 authorize-security-group-ingress --group-id $SG_ID --protocol tcp --port 8080 --cidr ${MY_IP}

# 3) latest Ubuntu 24.04 LTS AMI (Canonical SSM parameter)
AMI=$(aws ssm get-parameter --region "$REGION" \
  --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id \
  --query Parameter.Value --output text)

# 4) launch with the bootstrap user-data
INSTANCE_ID=$(aws ec2 run-instances --region "$REGION" --image-id "$AMI" --instance-type "$INSTANCE_TYPE" \
  --key-name "$KEY_NAME" --security-group-ids "$SG_ID" \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=20,VolumeType=gp3}' \
  --metadata-options HttpTokens=required \
  --user-data file://deploy/aws/user-data.sh \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=${NAME}}]" \
  --query 'Instances[0].InstanceId' --output text)
aws ec2 wait instance-running --region "$REGION" --instance-ids "$INSTANCE_ID"
IP=$(aws ec2 describe-instances --region "$REGION" --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)

echo "Instance $INSTANCE_ID is running at $IP (bootstrap takes ~5-10 min)."
echo "  ssh -i ${KEY_NAME}.pem ubuntu@${IP}"
echo "  tail -f /var/log/asteroid-bootstrap.log     # on the instance"
echo "  open http://${IP}/"
