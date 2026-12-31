package server

import (
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestScore(t *testing.T) {
	const valid = `{"transaction_id":"tx-1","card_token":"tok-1","amount":12.5,"merchant_id":"m-1","category":"grocery","timestamp":"2026-12-30T12:00:00Z"}`
	without := func(old, new string) string { return strings.Replace(valid, old, new, 1) }
	const badJSON = `{"error":"invalid JSON body"}`

	tests := []struct {
		name   string
		body   string
		status int
		want   string
	}{
		{"valid", valid, http.StatusOK, `{"transaction_id":"tx-1","decision":"APPROVE","score":0}`},
		{"empty body", "", http.StatusBadRequest, badJSON},
		{"broken JSON", `{"card_token":`, http.StatusBadRequest, badJSON},
		{"trailing data", valid + `{}`, http.StatusBadRequest, badJSON},
		{"wrong type", without(`12.5`, `"12.5"`), http.StatusBadRequest, badJSON},
		{"bad timestamp", without(`2026-12-30T12:00:00Z`, `yesterday`), http.StatusBadRequest, badJSON},
		{"too large", `{"card_token":"` + strings.Repeat("a", maxBodyBytes) + `"}`, http.StatusBadRequest, badJSON},
		{"no transaction_id", without(`"transaction_id":"tx-1",`, ""), http.StatusBadRequest, `{"error":"transaction_id is required"}`},
		{"no card_token", without(`"card_token":"tok-1",`, ""), http.StatusBadRequest, `{"error":"card_token is required"}`},
		{"blank card_token", without(`tok-1`, " "), http.StatusBadRequest, `{"error":"card_token is required"}`},
		{"zero amount", without(`12.5`, `0`), http.StatusBadRequest, `{"error":"amount must be greater than 0"}`},
		{"no merchant_id", without(`"merchant_id":"m-1",`, ""), http.StatusBadRequest, `{"error":"merchant_id is required"}`},
		{"no category", without(`"category":"grocery",`, ""), http.StatusBadRequest, `{"error":"category is required"}`},
		{"no timestamp", without(`,"timestamp":"2026-12-30T12:00:00Z"`, ""), http.StatusBadRequest, `{"error":"timestamp is required"}`},
	}

	router := NewRouter(slog.New(slog.DiscardHandler), nil)

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			rec := httptest.NewRecorder()
			req := httptest.NewRequest(http.MethodPost, "/api/v1/transactions/score", strings.NewReader(tt.body))
			router.ServeHTTP(rec, req)

			if rec.Code != tt.status {
				t.Errorf("status = %d, want %d", rec.Code, tt.status)
			}
			if got := strings.TrimSpace(rec.Body.String()); got != tt.want {
				t.Errorf("body = %s, want %s", got, tt.want)
			}
		})
	}
}
