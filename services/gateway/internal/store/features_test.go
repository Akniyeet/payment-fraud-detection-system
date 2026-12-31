package store

import (
	"context"
	"strconv"
	"testing"
	"time"

	"github.com/Akniyeet/payment-fraud-detection-system/services/gateway/internal/features"
)

func TestRecord(t *testing.T) {
	ctx := context.Background()
	rdb := newTestRedis(t)
	store := NewFeatures(rdb)
	now := time.Date(2026, 12, 31, 12, 0, 0, 0, time.UTC)

	record := func(id, card string, ago time.Duration, amount float64) features.Features {
		t.Helper()
		got, err := store.Record(ctx, features.Transaction{
			ID: id, CardToken: card, IP: "10.0.0.1", Amount: amount, Time: now.Add(-ago),
		})
		if err != nil {
			t.Fatal(err)
		}
		return got
	}

	record("old", "a", 8*24*time.Hour, 1000)
	record("week", "a", 3*24*time.Hour, 100)
	record("day", "a", 5*time.Hour, 20.5)
	record("hour", "a", 10*time.Minute, 4.25)
	record("other", "b", 5*time.Minute, 999)

	want := features.Features{TxCount1h: 1, TxCount24h: 2, TxCount7d: 3, AmountSum24h: 24.75, IPTxCount1h: 2}
	if got := record("now", "a", 0, 1); got != want {
		t.Errorf("features = %+v, want %+v", got, want)
	}
	if got := record("now", "a", 0, 1); got != want {
		t.Errorf("resent: features = %+v, want %+v", got, want)
	}

	for _, key := range []string{"cust:a:tx", "ip:10.0.0.1:tx"} {
		ttl, err := rdb.PTTL(ctx, key).Result()
		if err != nil || ttl <= 0 {
			t.Errorf("%s: ttl = %v, err = %v", key, ttl, err)
		}
	}
}

// BenchmarkRecord fails if a lookup takes more than 15 ms on average.
func BenchmarkRecord(b *testing.B) {
	ctx := context.Background()
	store := NewFeatures(newTestRedis(b))
	now := time.Now()
	record := func(id string, at time.Time) {
		tx := features.Transaction{ID: id, CardToken: "bench", IP: "10.0.0.2", Amount: 10, Time: at}
		if _, err := store.Record(ctx, tx); err != nil {
			b.Fatal(err)
		}
	}
	for i := range 500 {
		record("seed-"+strconv.Itoa(i), now.Add(-time.Duration(i)*time.Minute))
	}

	// One repeated ID keeps the history at a fixed size.
	for b.Loop() {
		record("bench", now)
	}

	if avg := b.Elapsed() / time.Duration(b.N); avg > 15*time.Millisecond {
		b.Fatalf("average lookup %v, limit 15ms", avg)
	}
}
