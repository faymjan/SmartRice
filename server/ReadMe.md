# 智慧稻作平台后端（多模块）

## 模块结构

```
CODE/server/
├── pom.xml                 # smart-rice-parent（聚合）
├── smart-rice-common/      # 公共基础设施
├── smart-rice-business/    # 业务模块
├── smart-rice-system/      # 系统模块
└── smart-rice-server/      # 启动模块
```

## 构建

Maven：`D:\environments\Java\apache-maven-3.6.3`（Java 17）

```powershell
cd CODE/server
$env:MAVEN_HOME = "D:\environments\Java\apache-maven-3.6.3"
$env:PATH = "$env:MAVEN_HOME\bin;$env:PATH"
mvn -pl smart-rice-server -am compile
mvn -pl smart-rice-server -am package
```

亦可使用 `smart-rice-server/mvnw.cmd`（需从 `CODE/server` 指定 `-f pom.xml`）。

Docker 全栈部署见仓库根目录 `DEPLOY/`。
