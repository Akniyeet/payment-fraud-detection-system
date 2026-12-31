package store

import (
	"context"
	"errors"
	"time"

	"github.com/redis/go-redis/v9"
)

const (
	verdictTTL = 24 * time.Hour
	// pendingTTL frees a key whose request died before saving.
	pendingTTL = 30 * time.Second
	keyPrefix  = "idem:"
)

// Verdicts stores scoring verdicts by idempotency key.
type Verdicts struct {
	rdb *redis.Client
}

// NewVerdicts returns a verdict store backed by rdb.
func NewVerdicts(rdb *redis.Client) *Verdicts {
	return &Verdicts{rdb: rdb}
}

// Claim atomically reserves key with an empty value (SET NX GET).
func (v *Verdicts) Claim(ctx context.Context, key string) ([]byte, bool, error) {
	old, err := v.rdb.SetArgs(ctx, keyPrefix+key, "", redis.SetArgs{Mode: "NX", Get: true, TTL: pendingTTL}).Result()
	switch {
	case errors.Is(err, redis.Nil):
		return nil, true, nil
	case err != nil:
		return nil, false, err
	case old == "":
		return nil, false, nil
	}
	return []byte(old), false, nil
}

// Save stores the verdict for 24 hours.
func (v *Verdicts) Save(ctx context.Context, key string, verdict []byte) error {
	return v.rdb.Set(ctx, keyPrefix+key, verdict, verdictTTL).Err()
}

// Release frees a claimed key so the request can be retried.
func (v *Verdicts) Release(ctx context.Context, key string) error {
	return v.rdb.Del(ctx, keyPrefix+key).Err()
}
