// Package middleware 提供登录认证与多用户身份隔离。
package middleware

import (
	"context"
	"net/http"
	"strings"

	"glm-chat/internal/auth"
)

type userKey struct{}

// UserFromRequest 取出认证中间件注入的登录用户名。
func UserFromRequest(r *http.Request) string {
	u, _ := r.Context().Value(userKey{}).(string)
	return u
}

// Require 校验登录 cookie 并把用户名注入请求 context。
// API 路径（/api 前缀）未登录返回 401，页面路径 302 到 /login。
func Require(store *auth.Store) func(http.Handler) http.Handler {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			token := ""
			if c, err := r.Cookie(auth.CookieName); err == nil {
				token = c.Value
			}
			u, err := store.UserByToken(token)
			if err != nil {
				if strings.HasPrefix(r.URL.Path, "/api") {
					w.Header().Set("Content-Type", "application/json; charset=utf-8")
					w.WriteHeader(http.StatusUnauthorized)
					_, _ = w.Write([]byte(`{"error":"unauthorized"}`))
					return
				}
				http.Redirect(w, r, "/login", http.StatusFound)
				return
			}
			ctx := context.WithValue(r.Context(), userKey{}, u.Username)
			next.ServeHTTP(w, r.WithContext(ctx))
		})
	}
}
