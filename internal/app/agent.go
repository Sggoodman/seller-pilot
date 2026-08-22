// Package app 负责 agent 的构建与运行期配置。
package app

import (
	"context"
	"fmt"
	"os"

	"google.golang.org/adk/v2/agent"
	"google.golang.org/adk/v2/agent/llmagent"
	openaimodel "google.golang.org/adk/v2/model/openaimodel"
)

const (
	// AgentName 同时用作 adkrest 请求中的 appName（WebUI 从 /list-apps 取该名字）。
	AgentName = "chat_agent"

	defaultBaseURL = "https://open.bigmodel.cn/api/v1"
	defaultModel   = "glm-4.7"
)

// Config 是模型接入配置，来自环境变量。
type Config struct {
	APIKey  string
	BaseURL string
	Model   string
}

// ConfigFromEnv 读取 ZAI_API_KEY / ZAI_BASE_URL / ZAI_MODEL，缺省值见常量。
func ConfigFromEnv() Config {
	cfg := Config{
		APIKey:  os.Getenv("ZAI_API_KEY"),
		BaseURL: os.Getenv("ZAI_BASE_URL"),
		Model:   os.Getenv("ZAI_MODEL"),
	}
	if cfg.BaseURL == "" {
		cfg.BaseURL = defaultBaseURL
	}
	if cfg.Model == "" {
		cfg.Model = defaultModel
	}
	return cfg
}

// NewAgent 构建挂在智谱 OpenAI Responses 端点上的聊天 agent。
func NewAgent(ctx context.Context, cfg Config) (agent.Agent, error) {
	if cfg.APIKey == "" {
		return nil, fmt.Errorf("环境变量 ZAI_API_KEY 未设置（智谱编码套餐 API key）")
	}
	m, err := openaimodel.NewModel(ctx, cfg.Model, &openaimodel.ClientConfig{
		APIKey:  cfg.APIKey,
		BaseURL: cfg.BaseURL,
	})
	if err != nil {
		return nil, fmt.Errorf("创建模型失败: %w", err)
	}
	return llmagent.New(llmagent.Config{
		Name:        AgentName,
		Model:       m,
		Description: "GLM 多用户网站聊天 agent",
		Instruction: "你是 GLM，一个乐于助人的 AI 助手。用用户使用的语言回答，做到准确、简洁、友好。",
	})
}
