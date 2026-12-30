package server

import (
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strings"
	"time"
)

const maxBodyBytes = 64 << 10

type scoreRequest struct {
	TransactionID string    `json:"transaction_id"`
	CardToken     string    `json:"card_token"`
	Amount        float64   `json:"amount"`
	MerchantID    string    `json:"merchant_id"`
	Category      string    `json:"category"`
	Timestamp     time.Time `json:"timestamp"`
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
	return nil
}

type scoreResponse struct {
	TransactionID string `json:"transaction_id"`
	Decision      string `json:"decision"`
	Score         int    `json:"score"`
}

type errorResponse struct {
	Error string `json:"error"`
}

// score validates a transaction and returns its decision.
// No rules or model exist yet, so every valid transaction is approved.
func score(w http.ResponseWriter, r *http.Request) {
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

	writeJSON(w, http.StatusOK, scoreResponse{
		TransactionID: req.TransactionID,
		Decision:      "APPROVE",
	})
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}
