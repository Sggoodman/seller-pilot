package middleware

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"regexp"
)

// userIDPath 匹配 adkrest 会话路由中的 user_id 段：/apps/{app_name}/users/{user_id}/...
var userIDPath = regexp.MustCompile(`^(/apps/[^/]+/users/)[^/]+(.*)$`)

// runRequestBody 是 /run 与 /run_sse 的请求体；newMessage 等字段用 RawMessage 原样透传，
// 只覆写身份字段，避免重新编码改变语义。
type runRequestBody struct {
	AppName             string          `json:"appName"`
	UserID              string          `json:"userId"`
	SessionID           string          `json:"sessionId"`
	NewMessage          json.RawMessage `json:"newMessage"`
	Streaming           bool            `json:"streaming,omitempty"`
	StateDelta          json.RawMessage `json:"stateDelta,omitempty"`
	FunctionCallEventID *string         `json:"functionCallEventId,omitempty"`
}

// EnforceIdentity 强制把请求身份改写为登录用户，防止 A 冒充 B 访问他人会话：
// adkrest 的 user_id 由客户端传入（路径参数或 /run 请求体），必须服务端覆盖。
// 需挂在认证中间件之后（从 context 读用户名），并作用于已剥离 /api 前缀的 adkrest 处理器。
// 只改写请求、不触碰响应，保证 /run_sse 的 SSE 流式输出（Flusher）不受影响。
func EnforceIdentity(appName string) func(http.Handler) http.Handler {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			username := UserFromRequest(r)
			if m := userIDPath.FindStringSubmatch(r.URL.Path); m != nil {
				r.URL.Path = m[1] + username + m[2]
			}
			if r.URL.Path == "/run" || r.URL.Path == "/run_sse" {
				if body, err := rewriteRunBody(r, username, appName); err == nil {
					r.Body = io.NopCloser(bytes.NewReader(body))
					r.ContentLength = int64(len(body))
				}
				// JSON 解析失败时放行，交给 adkrest 返回 400
			}
			next.ServeHTTP(w, r)
		})
	}
}

func rewriteRunBody(r *http.Request, username, appName string) ([]byte, error) {
	body, err := io.ReadAll(r.Body)
	if r.Body != nil {
		_ = r.Body.Close()
	}
	if err != nil {
		return nil, err
	}
	var req runRequestBody
	if err := json.Unmarshal(body, &req); err != nil {
		return nil, err
	}
	req.UserID = username
	req.AppName = appName
	return json.Marshal(req)
}
