// Package features defines the inputs and outputs of the feature store.
package features

import "time"

// Transaction is what the feature store records.
type Transaction struct {
	ID        string
	CardToken string
	IP        string // optional
	Amount    float64
	Time      time.Time
}

// Features describes the activity before a transaction, excluding itself.
type Features struct {
	TxCount1h    int     `json:"tx_count_1h"`
	TxCount24h   int     `json:"tx_count_24h"`
	TxCount7d    int     `json:"tx_count_7d"`
	AmountSum24h float64 `json:"amount_sum_24h"`
	IPTxCount1h  int     `json:"ip_tx_count_1h"`
}
