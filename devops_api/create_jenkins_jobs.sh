#!/bin/bash

# Jenkins 설정
JENKINS_URL="http://localhost:8080"
JENKINS_USER="admin"
JENKINS_TOKEN="${JENKINS_API_TOKEN}"  # 환경 변수로 설정 필요

# GitHub 저장소 정보
GITHUB_ORG="jeongyongwon"

# 서비스 목록
SERVICES=(
  "fastapi-service"
  "express-service"
  "springboot-service"
)

echo "========================================="
echo "Jenkins Build Jobs 생성 스크립트"
echo "========================================="
echo ""

# Jenkins가 실행 중인지 확인
echo "Jenkins 상태 확인 중..."
if ! curl -s -o /dev/null -w "%{http_code}" "$JENKINS_URL" | grep -q "200\|403"; then
    echo "❌ Jenkins에 연결할 수 없습니다. Jenkins가 실행 중인지 확인하세요."
    exit 1
fi
echo "✅ Jenkins 연결 확인"
echo ""

# 각 서비스에 대한 Pipeline Job 생성
for SERVICE in "${SERVICES[@]}"; do
    echo "----------------------------------------"
    echo "📦 $SERVICE Job 생성 중..."
    echo "----------------------------------------"

    # Job XML 생성
    cat > "/tmp/${SERVICE}-job.xml" <<EOF
<?xml version='1.1' encoding='UTF-8'?>
<flow-definition plugin="workflow-job@2.40">
  <description>${SERVICE} 빌드 파이프라인</description>
  <keepDependencies>false</keepDependencies>
  <properties>
    <org.jenkinsci.plugins.workflow.job.properties.PipelineTriggersJobProperty>
      <triggers>
        <com.cloudbees.jenkins.GitHubPushTrigger plugin="github@1.37.0">
          <spec></spec>
        </com.cloudbees.jenkins.GitHubPushTrigger>
      </triggers>
    </org.jenkinsci.plugins.workflow.job.properties.PipelineTriggersJobProperty>
  </properties>
  <definition class="org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition" plugin="workflow-cps@2.93">
    <scm class="hudson.plugins.git.GitSCM" plugin="git@4.11.0">
      <configVersion>2</configVersion>
      <userRemoteConfigs>
        <hudson.plugins.git.UserRemoteConfig>
          <url>https://github.com/${GITHUB_ORG}/${SERVICE}.git</url>
        </hudson.plugins.git.UserRemoteConfig>
      </userRemoteConfigs>
      <branches>
        <hudson.plugins.git.BranchSpec>
          <name>*/master</name>
        </hudson.plugins.git.BranchSpec>
      </branches>
      <doGenerateSubmoduleConfigurations>false</doGenerateSubmoduleConfigurations>
      <submoduleCfg class="list"/>
      <extensions/>
    </scm>
    <scriptPath>Jenkinsfile</scriptPath>
    <lightweight>true</lightweight>
  </definition>
  <triggers/>
  <disabled>false</disabled>
</flow-definition>
EOF

    # Jenkins CLI를 사용하여 Job 생성
    # 인증이 필요한 경우: --username $JENKINS_USER --password $JENKINS_TOKEN
    curl -X POST "$JENKINS_URL/createItem?name=${SERVICE}" \
         --header "Content-Type: application/xml" \
         --data-binary "@/tmp/${SERVICE}-job.xml" \
         2>/dev/null

    if [ $? -eq 0 ]; then
        echo "✅ $SERVICE Job 생성 완료"
    else
        echo "⚠️  $SERVICE Job 생성 실패 (이미 존재하거나 권한 부족)"
    fi

    # 임시 파일 삭제
    rm -f "/tmp/${SERVICE}-job.xml"
    echo ""
done

echo "========================================="
echo "Jenkins Jobs 생성 완료!"
echo "========================================="
echo ""
echo "📋 생성된 Jobs:"
for SERVICE in "${SERVICES[@]}"; do
    echo "  - $JENKINS_URL/job/${SERVICE}"
done
echo ""
echo "💡 다음 단계:"
echo "  1. Jenkins 웹 UI에서 각 Job 확인"
echo "  2. GitHub Webhook 설정 (선택사항)"
echo "  3. 각 Job 수동 실행 테스트"
echo ""
echo "🔧 수동 Job 생성 방법:"
echo "  1. Jenkins 웹 UI 접속: $JENKINS_URL"
echo "  2. 'New Item' 클릭"
echo "  3. 'Pipeline' 선택"
echo "  4. Pipeline > Definition: 'Pipeline script from SCM' 선택"
echo "  5. SCM: Git 선택"
echo "  6. Repository URL: https://github.com/${GITHUB_ORG}/{service-name}.git"
echo "  7. Branch: */master"
echo "  8. Script Path: Jenkinsfile"
echo ""
