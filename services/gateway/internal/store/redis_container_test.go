package store

import (
	"context"
	"testing"

	"github.com/redis/go-redis/v9"
	"github.com/testcontainers/testcontainers-go"
	rediscontainer "github.com/testcontainers/testcontainers-go/modules/redis"
)

// newTestRedis starts a throwaway Redis. It needs Docker.
func newTestRedis(tb testing.TB) *redis.Client {
	tb.Helper()
	ctx := context.Background()

	c, err := rediscontainer.Run(ctx, "redis:7-alpine")
	testcontainers.CleanupContainer(tb, c)
	if err != nil {
		tb.Fatalf("start redis: %v", err)
	}
	url, err := c.ConnectionString(ctx)
	if err != nil {
		tb.Fatalf("redis url: %v", err)
	}
	rdb, err := NewRedis(url)
	if err != nil {
		tb.Fatalf("redis client: %v", err)
	}
	tb.Cleanup(func() { _ = rdb.Close() })
	return rdb
}
