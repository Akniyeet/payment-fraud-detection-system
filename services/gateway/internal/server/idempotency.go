package server

import (
	"bytes"
	"context"
	"log/slog"
	"net/http"

	"github.com/go-chi/chi/v5/middleware"
)

const (
	idempotencyHeader = "X-Idempotency-Key"
	maxKeyLen         = 128
)

// VerdictStore keeps one verdict per idempotency key.
type VerdictStore interface {
	// Claim reserves a new key. If the key is already taken, claimed is false
	// and verdict is the saved one, or nil while the first request is running.
	Claim(ctx context.Context, key string) (verdict []byte, claimed bool, err error)
	Save(ctx context.Context, key string, verdict []byte) error
	Release(ctx context.Context, key string) error
}

// idempotent runs next at most once per key and replays its 200 response.
// Requests without the header pass through.
func idempotent(logger *slog.Logger, store VerdictStore) func(http.Handler) http.Handler {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			key := r.Header.Get(idempotencyHeader)
			if key == "" {
				next.ServeHTTP(w, r)
				return
			}
			if len(key) > maxKeyLen {
				writeRaw(w, http.StatusBadRequest, `{"error":"X-Idempotency-Key is too long"}`)
				return
			}

			verdict, claimed, err := store.Claim(r.Context(), key)
			switch {
			case err != nil:
				// Scoring without the claim could count the features twice.
				logger.Error("idempotency claim", "error", err)
				writeRaw(w, http.StatusServiceUnavailable, `{"error":"idempotency store unavailable"}`)
				return
			case !claimed && verdict == nil:
				writeRaw(w, http.StatusConflict, `{"error":"request with this key is in progress"}`)
				return
			case !claimed:
				writeRaw(w, http.StatusOK, string(verdict))
				return
			}

			// The result must be stored even if the client has disconnected.
			ctx := context.WithoutCancel(r.Context())
			var body bytes.Buffer
			ww := middleware.NewWrapResponseWriter(w, r.ProtoMajor)
			ww.Tee(&body)

			done := false
			defer func() {
				if done {
					return
				}
				if err := store.Release(ctx, key); err != nil {
					logger.Error("idempotency release", "error", err)
				}
			}()

			next.ServeHTTP(ww, r)

			if ww.Status() != http.StatusOK {
				return
			}
			// Keep the claim even if Save fails: the request has been scored.
			done = true
			if err := store.Save(ctx, key, body.Bytes()); err != nil {
				logger.Error("idempotency save", "error", err)
			}
		})
	}
}

func writeRaw(w http.ResponseWriter, status int, body string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_, _ = w.Write([]byte(body))
}
