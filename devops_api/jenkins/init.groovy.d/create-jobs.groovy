import jenkins.model.Jenkins
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import hudson.plugins.git.GitSCM
import hudson.plugins.git.BranchSpec
import hudson.plugins.git.UserRemoteConfig

println("=== Starting Jenkins Job Creation ===")

def jenkinsInstance = Jenkins.instance

// 보안 설정 비활성화
def securityRealm = jenkinsInstance.getSecurityRealm()
println("Current security realm: ${securityRealm.getClass().getName()}")

// 3개의 서비스 Job 생성
['fastapi-service', 'express-service', 'springboot-service'].each { jobName ->
    try {
        def job = jenkinsInstance.getItem(jobName)

        if (job != null) {
            println("Job '${jobName}' already exists, skipping...")
            return
        }

        println("Creating job: '${jobName}'")

        job = jenkinsInstance.createProject(WorkflowJob, jobName)
        job.setDescription("${jobName} 빌드 파이프라인 (자동 생성)")

        // Git SCM 설정
        def repoUrl = "https://github.com/jeongyongwon/${jobName}.git"
        def userRemoteConfigs = [new UserRemoteConfig(repoUrl, null, null, null)]
        def branches = [new BranchSpec('*/master')]
        def scm = new GitSCM(
            userRemoteConfigs,
            branches,
            null, // browser
            null, // gitTool
            [] // extensions
        )

        // Pipeline 설정 (Jenkinsfile from SCM)
        def definition = new CpsScmFlowDefinition(scm, "Jenkinsfile")
        definition.setLightweight(true)

        job.setDefinition(definition)
        job.save()

        println("✅ Job '${jobName}' created successfully")
    } catch (Exception e) {
        println("❌ Failed to create job '${jobName}': ${e.message}")
        e.printStackTrace()
    }
}

println("=== Job Creation Complete ===")
