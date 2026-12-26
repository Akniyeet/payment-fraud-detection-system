// Package store holds the gateway's storage clients.
package store

import "github.com/redis/go-redis/v9"

// NewRedis builds a client from a URL such as redis://localhost:6379/0.
// It does not connect until the first command.
func NewRedis(url string) (*redis.Client, error) {
	opts, err := redis.ParseURL(url)
	if err != nil {
		return nil, err
	}
	return redis.NewClient(opts), nil
}
