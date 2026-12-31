package main

import (
	"strings"
	"testing"
	"time"
)

func TestShardsAndChurn(t *testing.T) {
	for _, rate := range []int{0, 10, 50, 100, 500} {
		d := dataset{10, 3, rate}
		var out strings.Builder
		for s := 0; s < d.shards; s++ {
			if err := d.write(&out, s, time.Hour); err != nil {
				t.Fatal(err)
			}
		}
		lines := strings.Split(strings.TrimSpace(out.String()), "\n")
		seen := map[string]bool{}
		for _, line := range lines {
			key, _, _ := strings.Cut(line, " ")
			seen[key] = true
		}
		if len(lines) != 10 || len(seen) != 10 || strings.Count(out.String(), `generation="1"`) != map[int]int{10: 1, 50: 5, 100: 10}[rate] || (rate == 500 && strings.Count(out.String(), `generation="5"`) != 10) {
			t.Fatal(rate, out.String())
		}
	}
}
