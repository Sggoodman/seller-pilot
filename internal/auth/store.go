// Package auth 提供用户名+密码的注册登录与 token 会话管理，数据存 SQLite。
package auth

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/glebarez/sqlite"
	"golang.org/x/crypto/bcrypt"
	"gorm.io/gorm"
)

var (
	ErrUserExists   = errors.New("用户名已被注册")
	ErrBadCredentials = errors.New("用户名或密码错误")
	ErrInvalidToken = errors.New("登录已失效，请重新登录")
)

// TokenTTL 是登录 token 的有效期。
const TokenTTL = 7 * 24 * time.Hour

// CookieName 是携带登录 token 的 cookie 名。
const CookieName = "glm_session"

type User struct {
	ID        uint   `gorm:"primaryKey"`
	Username  string `gorm:"uniqueIndex;size:64;not null"`
	Password  []byte `gorm:"not null"` // bcrypt 哈希
	CreatedAt time.Time
}

type AuthToken struct {
	Token     string    `gorm:"primaryKey;size:64"`
	UserID    uint      `gorm:"index;not null"`
	ExpiresAt time.Time `gorm:"not null"`
}

// Store 管理用户与登录 token。
type Store struct {
	db *gorm.DB
}

// OpenStore 打开（并按需迁移）users 数据库。
func OpenStore(path string) (*Store, error) {
	db, err := gorm.Open(sqlite.Open(path), &gorm.Config{})
	if err != nil {
		return nil, fmt.Errorf("打开用户数据库失败: %w", err)
	}
	if err := db.AutoMigrate(&User{}, &AuthToken{}); err != nil {
		return nil, fmt.Errorf("迁移用户表失败: %w", err)
	}
	return &Store{db: db}, nil
}

func validate(username, password string) error {
	username = strings.TrimSpace(username)
	if l := len(username); l < 2 || l > 32 {
		return errors.New("用户名长度须为 2-32 个字符")
	}
	if strings.ContainsAny(username, " \t") {
		return errors.New("用户名不能包含空白字符")
	}
	if len(password) < 6 {
		return errors.New("密码至少 6 位")
	}
	if len(password) > 72 {
		return errors.New("密码过长（最多 72 位）")
	}
	return nil
}

// Create 注册新用户，成功返回该用户。
func (s *Store) Create(username, password string) (*User, error) {
	username = strings.TrimSpace(username)
	if err := validate(username, password); err != nil {
		return nil, err
	}
	hash, err := bcrypt.GenerateFromPassword([]byte(password), bcrypt.DefaultCost)
	if err != nil {
		return nil, err
	}
	u := &User{Username: username, Password: hash}
	if err := s.db.Create(u).Error; err != nil {
		return nil, ErrUserExists
	}
	return u, nil
}

// Verify 校验用户名密码。
func (s *Store) Verify(username, password string) (*User, error) {
	var u User
	if err := s.db.Where("username = ?", strings.TrimSpace(username)).First(&u).Error; err != nil {
		return nil, ErrBadCredentials
	}
	if bcrypt.CompareHashAndPassword(u.Password, []byte(password)) != nil {
		return nil, ErrBadCredentials
	}
	return &u, nil
}

// NewToken 为用户签发新 token。
func (s *Store) NewToken(userID uint) (string, error) {
	b := make([]byte, 32)
	if _, err := rand.Read(b); err != nil {
		return "", err
	}
	token := hex.EncodeToString(b)
	t := &AuthToken{Token: token, UserID: userID, ExpiresAt: time.Now().Add(TokenTTL)}
	if err := s.db.Create(t).Error; err != nil {
		return "", err
	}
	return token, nil
}

// UserByToken 用 token 换用户；顺带清理该用户的过期 token。
func (s *Store) UserByToken(token string) (*User, error) {
	if token == "" {
		return nil, ErrInvalidToken
	}
	var t AuthToken
	if err := s.db.Where("token = ? AND expires_at > ?", token, time.Now()).First(&t).Error; err != nil {
		return nil, ErrInvalidToken
	}
	s.db.Where("user_id = ? AND expires_at <= ?", t.UserID, time.Now()).Delete(&AuthToken{})
	var u User
	if err := s.db.First(&u, t.UserID).Error; err != nil {
		return nil, ErrInvalidToken
	}
	return &u, nil
}

// DeleteToken 登出时吊销 token。
func (s *Store) DeleteToken(token string) {
	s.db.Where("token = ?", token).Delete(&AuthToken{})
}
