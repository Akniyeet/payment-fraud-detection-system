package store

import (
	"context"
	_ "embed"
	"fmt"
	"strconv"
	"time"

	"github.com/redis/go-redis/v9"

	"github.com/Akniyeet/payment-fraud-detection-system/services/gateway/internal/features"
)

const (
	cardWindow = 7 * 24 * time.Hour
	ipWindow   = time.Hour
)

// record.lua reads the windows and adds the transaction in one atomic step.
// Removing the member first keeps a resent transaction from counting itself.
//
//go:embed record.lua
var recordLua string
var recordScript = redis.NewScript(recordLua)

// Features keeps sliding-window state per card and per IP.
type Features struct {
	rdb *redis.Client
}

// NewFeatures returns a feature store backed by rdb.
func NewFeatures(rdb *redis.Client) *Features {
	return &Features{rdb: rdb}
}

// Record returns the features preceding tx and adds tx to the windows.
func (f *Features) Record(ctx context.Context, tx features.Transaction) (features.Features, error) {
	keys := []string{"cust:" + tx.CardToken + ":tx"}
	if tx.IP != "" {
		keys = append(keys, "ip:"+tx.IP+":tx")
	}
	amount := strconv.FormatFloat(tx.Amount, 'f', -1, 64)

	res, err := recordScript.Run(ctx, f.rdb, keys,
		tx.Time.UnixMilli(),
		amount+"|"+tx.ID,
		tx.CardToken+"|"+tx.ID,
		cardWindow.Milliseconds(),
		ipWindow.Milliseconds(),
	).Slice()
	if err != nil {
		return features.Features{}, err
	}

	var out features.Features
	if len(res) != 5 {
		return out, fmt.Errorf("feature script returned %d values", len(res))
	}
	for i, dst := range []*int{&out.TxCount1h, &out.TxCount24h, &out.TxCount7d} {
		n, ok := res[i].(int64)
		if !ok {
			return out, fmt.Errorf("feature script: count %d is %T", i, res[i])
		}
		*dst = int(n)
	}
	sum, ok := res[3].(string)
	if !ok {
		return out, fmt.Errorf("feature script: sum is %T", res[3])
	}
	if out.AmountSum24h, err = strconv.ParseFloat(sum, 64); err != nil {
		return out, err
	}
	n, ok := res[4].(int64)
	if !ok {
		return out, fmt.Errorf("feature script: IP count is %T", res[4])
	}
	out.IPTxCount1h = int(n)
	return out, nil
}
