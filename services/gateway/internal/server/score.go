package server

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/netip"
	"strings"
	"time"

	"github.com/Akniyeet/payment-fraud-detection-system/services/gateway/internal/features"
)

const maxBodyBytes = 64 << 10

// FeatureStore records a transaction and returns the features preceding it.
type FeatureStore interface {
	Record(ctx context.Context, tx features.Transaction) (features.Features, error)
}

type scoreRequest struct {
	TransactionID string    `json:"transaction_id"`
	CardToken     string    `json:"card_token"`
	Amount        float64   `json:"amount"`
	MerchantID    string    `json:"merchant_id"`
	Category      string    `json:"category"`
	Timestamp     time.Time `json:"timestamp"`
	IPAddress     string    `json:"ip_address"` // optional
}

func (req scoreRequest) validate() error {
	switch {
	case strings.TrimSpace(req.TransactionID) == "":
		return errors.New("transaction_id is required")
	case strings.TrimSpace(req.CardToken) == "":
		return errors.New("card_token is required")
	case req.Amount <= 0:
		return errors.New("amount must be greater than 0")
	case strings.TrimSpace(req.MerchantID) == "":
		return errors.New("merchant_id is required")
	case strings.TrimSpace(req.Category) == "":
		return errors.New("category is required")
	case req.Timestamp.IsZero():
		return errors.New("timestamp is required")
	}
	if req.IPAddress != "" {
		if _, err := netip.ParseAddr(req.IPAddress); err != nil {
			return errors.New("ip_address is invalid")
		}
	}
	return nil
}

type scoreResponse struct {
	TransactionID string `json:"transaction_id"`
	Decision      string `json:"decision"`
	Score         int    `json:"score"`

	Features features.Features `json:"features"`
}

type errorResponse struct {
	Error string `json:"error"`
}

// score validates a transaction, records its features and returns a decision.
// No rules or model exist yet, so every valid transaction is approved.
func score(logger *slog.Logger, store FeatureStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBodyBytes))

		var req scoreRequest
		if err := dec.Decode(&req); err != nil {
			writeJSON(w, http.StatusBadRequest, errorResponse{"invalid JSON body"})
			return
		}
		if _, err := dec.Token(); err != io.EOF {
			writeJSON(w, http.StatusBadRequest, errorResponse{"invalid JSON body"})
			return
		}
		if err := req.validate(); err != nil {
			writeJSON(w, http.StatusBadRequest, errorResponse{err.Error()})
			return
		}

		feats, err := store.Record(r.Context(), features.Transaction{
			ID:        req.TransactionID,
			CardToken: req.CardToken,
			IP:        req.IPAddress,
			Amount:    req.Amount,
			Time:      req.Timestamp,
		})
		if err != nil {
			logger.Error("record features", "error", err)
			writeJSON(w, http.StatusServiceUnavailable, errorResponse{"feature store unavailable"})
			return
		}

		writeJSON(w, http.StatusOK, scoreResponse{
			TransactionID: req.TransactionID,
			Decision:      "APPROVE",
			Features:      feats,
		})
	}
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}
