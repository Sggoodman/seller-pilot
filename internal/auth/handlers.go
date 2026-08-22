package auth

import (
	"fmt"
	"html/template"
	"net/http"
)

const loginPage = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GLM Chat - 登录</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
         background: #f7f8fa; min-height: 100vh; display: flex; align-items: center; justify-content: center; }
  .card { background: #fff; width: 380px; padding: 40px 36px; border-radius: 12px;
          box-shadow: 0 2px 16px rgba(0,0,0,.08); }
  h1 { font-size: 22px; color: #1a1a1a; text-align: center; margin-bottom: 8px; }
  p.sub { font-size: 13px; color: #999; text-align: center; margin-bottom: 28px; }
  .tabs { display: flex; margin-bottom: 24px; border-bottom: 1px solid #eee; }
  .tabs button { flex: 1; padding: 10px 0; background: none; border: none; font-size: 15px;
                 color: #999; cursor: pointer; border-bottom: 2px solid transparent; }
  .tabs button.active { color: #1652f0; border-bottom-color: #1652f0; font-weight: 600; }
  label { display: block; font-size: 13px; color: #555; margin: 14px 0 6px; }
  input { width: 100%; padding: 11px 12px; border: 1px solid #ddd; border-radius: 8px; font-size: 14px; }
  input:focus { outline: none; border-color: #1652f0; }
  .btn { width: 100%; margin-top: 24px; padding: 12px 0; background: #1652f0; color: #fff;
         border: none; border-radius: 8px; font-size: 15px; cursor: pointer; }
  .btn:hover { background: #0d41c9; }
  .err { color: #e54d42; font-size: 13px; text-align: center; margin-top: 14px; min-height: 18px; }
</style>
</head>
<body>
<div class="card">
  <h1>GLM Chat</h1>
  <p class="sub">多用户 AI 聊天助手</p>
  <div class="tabs">
    <button type="button" id="tab-login" class="active" onclick="switchTab(true)">登录</button>
    <button type="button" id="tab-reg" onclick="switchTab(false)">注册</button>
  </div>
  <form id="form-login" method="post" action="/login">
    <label>用户名</label><input name="username" required autofocus>
    <label>密码</label><input name="password" type="password" required>
    <button class="btn" type="submit">登录</button>
  </form>
  <form id="form-reg" method="post" action="/register" style="display:none">
    <label>用户名</label><input name="username" required>
    <label>密码（至少 6 位）</label><input name="password" type="password" required minlength="6">
    <label>确认密码</label><input name="password2" type="password" required minlength="6">
    <button class="btn" type="submit">注册并进入</button>
  </form>
  <p class="err">{{.Error}}</p>
</div>
<script>
function switchTab(login) {
  document.getElementById('form-login').style.display = login ? '' : 'none';
  document.getElementById('form-reg').style.display = login ? 'none' : '';
  document.getElementById('tab-login').classList.toggle('active', login);
  document.getElementById('tab-reg').classList.toggle('active', !login);
}
</script>
</body>
</html>`

var loginTmpl = template.Must(template.New("login").Parse(loginPage))

func (s *Store) serveLogin(w http.ResponseWriter, r *http.Request) {
	loginTmpl.Execute(w, map[string]any{"Error": r.URL.Query().Get("error")})
}

func (s *Store) setCookie(w http.ResponseWriter, token string) {
	http.SetCookie(w, &http.Cookie{
		Name:     CookieName,
		Value:    token,
		Path:     "/",
		HttpOnly: true,
		SameSite: http.SameSiteLaxMode,
		MaxAge:   int(TokenTTL.Seconds()),
	})
}

func (s *Store) login(w http.ResponseWriter, r *http.Request) {
	if err := r.ParseForm(); err != nil {
		http.Redirect(w, r, "/login?error=请求格式错误", http.StatusFound)
		return
	}
	u, err := s.Verify(r.PostFormValue("username"), r.PostFormValue("password"))
	if err != nil {
		http.Redirect(w, r, "/login?error="+err.Error(), http.StatusFound)
		return
	}
	token, err := s.NewToken(u.ID)
	if err != nil {
		http.Redirect(w, r, "/login?error=服务暂不可用，请稍后再试", http.StatusFound)
		return
	}
	s.setCookie(w, token)
	http.Redirect(w, r, "/ui/", http.StatusFound)
}

func (s *Store) register(w http.ResponseWriter, r *http.Request) {
	if err := r.ParseForm(); err != nil {
		http.Redirect(w, r, "/login?error=请求格式错误", http.StatusFound)
		return
	}
	username := r.PostFormValue("username")
	password := r.PostFormValue("password")
	if password == "" || password != r.PostFormValue("password2") {
		http.Redirect(w, r, "/login?error=两次输入的密码不一致", http.StatusFound)
		return
	}
	u, err := s.Create(username, password)
	if err != nil {
		http.Redirect(w, r, "/login?error="+fmt.Sprintf("%v", err), http.StatusFound)
		return
	}
	token, err := s.NewToken(u.ID)
	if err != nil {
		http.Redirect(w, r, "/login?error=服务暂不可用，请稍后再试", http.StatusFound)
		return
	}
	s.setCookie(w, token)
	http.Redirect(w, r, "/ui/", http.StatusFound)
}

func (s *Store) logout(w http.ResponseWriter, r *http.Request) {
	if c, err := r.Cookie(CookieName); err == nil {
		s.DeleteToken(c.Value)
	}
	http.SetCookie(w, &http.Cookie{Name: CookieName, Value: "", Path: "/", MaxAge: -1})
	http.Redirect(w, r, "/login", http.StatusFound)
}

// Handlers 返回 (method, pattern, handler) 三元组，由 main 装配到 gorilla/mux。
func (s *Store) Handlers() []struct {
	Method  string
	Pattern string
	Handle  http.HandlerFunc
} {
	return []struct {
		Method  string
		Pattern string
		Handle  http.HandlerFunc
	}{
		{http.MethodGet, "/login", s.serveLogin},
		{http.MethodPost, "/login", s.login},
		{http.MethodPost, "/register", s.register},
		{http.MethodPost, "/logout", s.logout},
	}
}
