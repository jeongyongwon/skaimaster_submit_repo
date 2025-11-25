FROM jenkins/jenkins:lts

USER root

# 필수 도구 설치
RUN apt-get update && apt-get install -y \
    curl \
    git \
    maven \
    && rm -rf /var/lib/apt/lists/*

USER jenkins

# 플러그인 사전 설치 (버전 자동 해결)
RUN jenkins-plugin-cli --plugins \
    git \
    workflow-aggregator \
    pipeline-stage-view \
    github \
    matrix-auth

# 초기화 스크립트 복사
COPY init.groovy.d/ /usr/share/jenkins/ref/init.groovy.d/

ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false"
