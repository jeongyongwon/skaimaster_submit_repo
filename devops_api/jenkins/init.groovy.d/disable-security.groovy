import jenkins.model.Jenkins

println("=== Disabling Jenkins Security ===")

def instance = Jenkins.getInstance()

// 보안 완전 비활성화
instance.disableSecurity()

instance.save()

println("✅ Jenkins security disabled - no authentication required")
