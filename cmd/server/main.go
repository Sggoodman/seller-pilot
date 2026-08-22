// glm-chat：基于 Google ADK for Go 的多用户网站聊天 agent。
// 模型走智谱编码套餐（OpenAI Responses 兼容端点），前端用 ADK 自带 WebUI，
// 自建用户名+密码登录层，并通过身份改写中间件保证多用户会话隔离。
package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"time"

	"github.com/glebarez/sqlite"
	"github.com/gorilla/mux"

	"google.golang.org/adk/v2/agent"
	"google.golang.org/adk/v2/artifact"
	"google.golang.org/adk/v2/cmd/launcher/web/webui"
	"google.golang.org/adk/v2/memory"
	"google.golang.org/adk/v2/server/adkrest"
	dbsession "google.golang.org/adk/v2/session/database"

	"glm-chat/internal/app"
	"glm-chat/internal/auth"
	"glm-chat/internal/middleware"
)

func envOr(key, def string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return def
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	root, err := app.NewAgent(ctx, app.ConfigFromEnv())
	if err != nil {
		log.Fatalf("构建 agent 失败: %v", err)
	}

	if err := os.MkdirAll("data", 0o755); err != nil {
		log.Fatalf("创建 data 目录失败: %v", err)
	}

	// adk 会话库与用户库分成两个 SQLite 文件：
	// NewSessionService 内部自行 gorm.Open，共用一文件会形成两条连接写同一库。
	sessionSvc, err := dbsession.NewSessionService(sqlite.Open("data/sessions.db"))
	if err != nil {
		log.Fatalf("打开会话数据库失败: %v", err)
	}
	if err := dbsession.AutoMigrate(sessionSvc); err != nil {
		log.Fatalf("迁移会话表失败: %v", err)
	}

	authStore, err := auth.OpenStore("data/users.db")
	if err != nil {
		log.Fatalf("打开用户数据库失败: %v", err)
	}

	restServer, err := adkrest.NewServer(adkrest.ServerConfig{
		SessionService:  sessionSvc,
		MemoryService:   memory.InMemoryService(),
		ArtifactService: artifact.InMemoryService(),
		AgentLoader:     agent.NewSingleLoader(root),
		SSEWriteTimeout: 5 * time.Minute,
	})
	if err != nil {
		log.Fatalf("创建 REST 服务失败: %v", err)
	}

	port := envOr("PORT", "8080")

	router := mux.NewRouter()
	for _, h := range authStore.Handlers() {
		router.HandleFunc(h.Pattern, h.Handle).Methods(h.Method)
	}

	authed := router.NewRoute().Subrouter()
	authed.Use(middleware.Require(authStore))

	// ADK WebUI（内嵌静态资源）；backendAddress 是浏览器视角的 API 绝对地址
	type addSubrouter interface{ AddSubrouter(*mux.Router, string, string) }
	ui, ok := webui.NewLauncher().(addSubrouter)
	if !ok {
		log.Fatal("webui launcher 不支持 AddSubrouter，adk 版本可能不兼容")
	}
	ui.AddSubrouter(authed, "/ui/", fmt.Sprintf("http://localhost:%s/api", port))

	// adkrest API：StripPrefix 为外层先剥掉 /api 前缀，内层 EnforceIdentity 改写剥离后的路径与请求体
	api := http.StripPrefix("/api", middleware.EnforceIdentity(app.AgentName)(restServer))
	authed.PathPrefix("/api").Handler(api)

	srv := &http.Server{
		Addr:              ":" + port,
		Handler:           router,
		ReadHeaderTimeout: 10 * time.Second,
	}

	go func() {
		log.Printf("GLM Chat 已启动: http://localhost:%s/ui/ （模型 %s）", port, app.ConfigFromEnv().Model)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("HTTP 服务异常退出: %v", err)
		}
	}()

	<-ctx.Done()
	shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	_ = srv.Shutdown(shutdownCtx)
}
