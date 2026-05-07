import boto3
client = boto3.client('ec2')
elbv2 = boto3.client('elbv2')

def create_key_pair(pjt_name):
    key_pair = client.create_key_pair(
        KeyName=f'{pjt_name}-key',
        KeyType='rsa',
        TagSpecifications=[
            {
                'ResourceType': 'key-pair',
                'Tags': [
                    {
                        'Key': 'Name',
                        'Value': f'{pjt_name}-key'
                    },
                ]
            },
        ],
        KeyFormat='ppk',
    )
    key = open(f'{pjt_name}-key.ppk', 'w')
    key.write(key_pair['KeyMaterial'])
    # key 파일 닫아주기
    key.close()
    key_name = key_pair['KeyName']

    return key_name

# 보안그룹 생성 - 베스천호스트용
def create_security_group_bastion(pjt_name, vpc_id):
    security_group_bastion = client.create_security_group(
        Description=f'{pjt_name}-bastion-sg',
        GroupName=f'{pjt_name}-bastion-sg',
        VpcId=vpc_id,
        TagSpecifications=[
            {
                'ResourceType': 'security-group',
                'Tags': [
                    {
                        'Key': 'Name',
                        'Value': f'{pjt_name}-bastion-sg'
                    },
                ]
            },
        ],
    )

    #Ingress(인바운드)만 정하면 됨
    client.authorize_security_group_ingress(
        GroupId=security_group_bastion['GroupId'],
        #IpPermissions에 권한이 들어가면 됨
        IpPermissions=[
            {
                'IpProtocol': 'tcp',
                'FromPort': 22,
                'ToPort': 22,
                'IpRanges': [
                    {
                        'Description': 'Allow SSH',
                        'CidrIp': '0.0.0.0/0'
                    },
                ],
            },
        ],
    )
    sg_bastion_id = security_group_bastion['GroupId']
    return sg_bastion_id

# 보안그룹 생성 - ALB용
def create_security_group_alb(pjt_name, vpc_id):
    security_group_alb = client.create_security_group(
        Description=f'{pjt_name}-alb-sg',
        GroupName=f'{pjt_name}-alb-sg',
        VpcId=vpc_id,
        TagSpecifications=[
            {
                'ResourceType': 'security-group',
                'Tags': [
                    {
                        'Key': 'Name',
                        'Value': f'{pjt_name}-alb-sg'
                    },
                ]
            },
        ],
    )

    #Ingress(인바운드)만 정하면 됨
    client.authorize_security_group_ingress(
        GroupId=security_group_alb['GroupId'],
        #IpPermissions에 권한이 들어가면 됨
        IpPermissions=[
            {
                'IpProtocol': 'tcp',
                'FromPort': 80,
                'ToPort': 80,
                'IpRanges': [
                    {
                        'Description': 'Allow HTTP',
                        'CidrIp': '0.0.0.0/0'
                    },
                ],
            },
            {
                'IpProtocol': 'tcp',
                'FromPort': 443,
                'ToPort': 443,
                'IpRanges': [
                    {
                        'Description': 'Allow HTTPS',
                        'CidrIp': '0.0.0.0/0'
                    },
                ],
            },
        ],
    )
    sg_alb_id = security_group_alb['GroupId']
    return sg_alb_id


# 보안그룹 생성 - 웹 서버용
def create_security_group_web(pjt_name, vpc_id, sg_bastion_id, sg_alb_id):
    security_group_web = client.create_security_group(
        Description=f'{pjt_name}-web-sg',
        GroupName=f'{pjt_name}-web-sg',
        VpcId=vpc_id,
        TagSpecifications=[
            {
                'ResourceType': 'security-group',
                'Tags': [
                    {
                        'Key': 'Name',
                        'Value': f'{pjt_name}-web-sg'
                    },
                ]
            },
        ],
    )

    #Ingress(인바운드)만 정하면 됨
    client.authorize_security_group_ingress(
        GroupId=security_group_web['GroupId'],
        #IpPermissions에 권한이 들어가면 됨
        IpPermissions=[
            {
                'IpProtocol': 'tcp',
                'FromPort': 22,
                'ToPort': 22,
                'UserIdGroupPairs': [
                    {
                        'Description': 'Allow SSH',
                        # CidrIp가 아닌 GroupID
                        'GroupId': sg_bastion_id,
                    },
                ],
            },
            {
                'IpProtocol': 'tcp',
                'FromPort': 80,
                'ToPort': 80,
                'UserIdGroupPairs': [
                    {
                        'Description': 'Allow HTTP',
                        'GroupId': sg_alb_id
                    },
                ],
            },
        ],
    )
    sg_web_id = security_group_web['GroupId']
    return sg_web_id

# 인스턴스 시작, 베스천 호스트 생성
def create_ec2_bastion(pjt_name, ami, key_name, sg_bastion_id, pub_sn2_id):
    bastion = client.run_instances(
        ImageId=ami,
        InstanceType='t3.micro',
        KeyName=key_name,
        MaxCount=1,
        MinCount=1,
        #서브넷ID, 보안그룹ID는 네트워크 인터페이스에 넣는다.
        NetworkInterfaces=[
            {
            'AssociatePublicIpAddress': True,
            'DeviceIndex': 0,
            'Groups': [
                sg_bastion_id,
            ],
            'SubnetId': pub_sn2_id,
            },
        ],
        TagSpecifications=[
            {
                'ResourceType': 'instance',
                'Tags': [
                    {
                        'Key': 'Name',
                        'Value': f'{pjt_name}-bastion',
                    },
                ],
            },
        ],
    )
    #주의
    # [] 리스트 괄호 안에 {} 중괄호
    # 인스턴스 아래의 리스트 자료 0번째에 있는 자료
    # return 값 설명 다시보기
    # https://docs.aws.amazon.com/boto3/latest/reference/services/ec2/client/run_instances.html
    bastion_id = bastion['Instances'][0]['InstanceId']
    return bastion_id

def create_ec2_web1(pjt_name, ami, key_name, sg_web_id, pri_sn3_id, web1_user_data):
    web1 = client.run_instances(
        ImageId=ami,
        InstanceType='t3.micro',
        KeyName=key_name,
        MaxCount=1,
        MinCount=1,
        UserData=web1_user_data,
        #서브넷ID, 보안그룹ID는 네트워크 인터페이스에 넣는다.
        NetworkInterfaces=[
            {
            'AssociatePublicIpAddress': False,
            'DeviceIndex': 0,
            'Groups': [
                sg_web_id,
            ],
            'SubnetId': pri_sn3_id,
            },
        ],
        TagSpecifications=[
            {
                'ResourceType': 'instance',
                'Tags': [
                    {
                        'Key': 'Name',
                        'Value': f'{pjt_name}-web-server1',
                    },
                ],
            },
        ],
    )
    web1_id = web1['Instances'][0]['InstanceId']
    waiter = client.get_waiter('instance_running')
    waiter.wait(InstanceIds=[web1_id])
    return web1_id

def create_ec2_web2(pjt_name, ami, key_name, sg_web_id, pri_sn4_id, web2_user_data):
    web2 = client.run_instances(
        ImageId=ami,
        InstanceType='t3.micro',
        KeyName=key_name,
        MaxCount=1,
        MinCount=1,
        UserData=web2_user_data,
        #서브넷ID, 보안그룹ID는 네트워크 인터페이스에 넣는다.
        NetworkInterfaces=[
            {
            'AssociatePublicIpAddress': False,
            'DeviceIndex': 0,
            'Groups': [
                sg_web_id,
            ],
            'SubnetId': pri_sn4_id,
            },
        ],
        TagSpecifications=[
            {
                'ResourceType': 'instance',
                'Tags': [
                    {
                        'Key': 'Name',
                        'Value': f'{pjt_name}-web-server2',
                    },
                ],
            },
        ],
    )
    web2_id = web2['Instances'][0]['InstanceId']
    waiter = client.get_waiter('instance_running')
    waiter.wait(InstanceIds=[web2_id])
    return web2_id

# 어플리케이션 로드밸런서 생성
def create_alb_web(pjt_name, pub_sn_ids, sg_alb_ids, vpc_id, web1_id, web2_id):
    alb_web = elbv2.create_load_balancer(
        Name=f'{pjt_name}-alb-web',
        # pub_sn_ids 리스트 자료형 넣어야함
        Subnets=pub_sn_ids,
        SecurityGroups=sg_alb_ids,
        Scheme='internet-facing',
        Tags=[
            {
                'Key': 'Name',
                'Value': f'{pjt_name}-alb-web'
            },
        ],
        Type='application',
        IpAddressType='ipv4',
    )

    # 대상그룹
    # 식별자는 _(언더바)를 사용.
    tg_web = elbv2.create_target_group(
        Name='string',
        Protocol='HTTP',
        Port=80,
        VpcId=vpc_id,
        HealthCheckProtocol='HTTP',
        HealthCheckPort='80',
        HealthCheckEnabled=True,
        HealthCheckPath='/',
        HealthCheckIntervalSeconds=10,
        HealthCheckTimeoutSeconds=3,
        HealthyThresholdCount=3,
        UnhealthyThresholdCount=3,
        TargetType='instance',
        Tags=[
            {
                'Key': 'Name',
                'Value': f'{pjt_name}-tg-web'
            },
        ],
        IpAddressType='ipv4',
    )

    # 대상그룹 지정(웹서버들을 대상그룹에 포함)
    register_web = elbv2.register_targets(
        # ARN: 아마존 리소스 네임 약자
        TargetGroupArn=tg_web['TargetGroups'][0]['TargetGroupArn'],
        Targets=[
            {
                'Id': web1_id,
                'Port': 80,
            },
            {
                'Id': web2_id,
                'Port': 80,
            },
        ]
    )

    # 리스너 설정 
    listener_web = elbv2.create_listener(
        DefaultActions=[
            {
                'TargetGroupArn': tg_web['TargetGroups'][0]['TargetGroupArn'],
                'Type': 'forward',
            },
        ],
        LoadBalancerArn=alb_web['LoadBalancers'][0]['LoadBalancerArn'],
        Port=80,
        Protocol='HTTP',
    )

    alb_arn = alb_web['LoadBalancers'][0]['LoadBalancerArn']
    tg_arn = tg_web['TargetGroups'][0]['TargetGroupArn']
    return alb_arn, tg_arn
