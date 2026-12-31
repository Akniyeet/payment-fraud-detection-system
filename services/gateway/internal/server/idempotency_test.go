package server

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

type fakeStore struct {
	m   map[string][]byte
	err error
}

func (s *fakeStore) Claim(_ context.Context, key string) ([]byte, bool, error) {
	if s.err != nil {
		return nil, false, s.err
	}
	if v, ok := s.m[key]; ok {
		return v, false, nil
	}
	s.m[key] = nil
	return nil, true, nil
}

func (s *fakeStore) Save(_ context.Context, key string, v []byte) error {
	s.m[key] = v
	return nil
}

func (s *fakeStore) Release(_ context.Context, key string) error {
	delete(s.m, key)
	return nil
}

func TestIdempotent(t *testing.T) {
	store := &fakeStore{m: map[string][]byte{"busy": nil}}
	calls, status := 0, http.StatusOK
	h := idempotent(slog.New(slog.DiscardHandler), store)(http.HandlerFunc(
		func(w http.ResponseWriter, _ *http.Request) {
			calls++
			writeRaw(w, status, `{"decision":"APPROVE"}`)
		}))

	// Steps share the store and run in order.
	steps := []struct {
		name      string
		key       string
		handler   int
		want      int
		wantCalls int
	}{
		{"first", "a", 200, 200, 1},
		{"repeat", "a", 200, 200, 1},
		{"other key", "b", 200, 200, 2},
		{"no key", "", 200, 200, 3},
		{"no key again", "", 200, 200, 4},
		{"in progress", "busy", 200, 409, 4},
		{"too long", strings.Repeat("k", maxKeyLen+1), 200, 400, 4},
		{"failure", "c", 400, 400, 5},
		{"retry after failure", "c", 200, 200, 6},
	}
	for _, s := range steps {
		status = s.handler
		req := httptest.NewRequest(http.MethodPost, "/", nil)
		req.Header.Set(idempotencyHeader, s.key)
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, req)

		if rec.Code != s.want || calls != s.wantCalls {
			t.Errorf("%s: status %d, calls %d; want %d, %d", s.name, rec.Code, calls, s.want, s.wantCalls)
		}
		if s.want == http.StatusOK && rec.Body.String() != `{"decision":"APPROVE"}` {
			t.Errorf("%s: body %q", s.name, rec.Body.String())
		}
	}

	store.err = errors.New("down")
	req := httptest.NewRequest(http.MethodPost, "/", nil)
	req.Header.Set(idempotencyHeader, "d")
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusServiceUnavailable || calls != 6 {
		t.Errorf("store down: status %d, calls %d", rec.Code, calls)
	}
}
