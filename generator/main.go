package main

import (
	"bufio"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"strconv"
	"time"
)

type dataset struct{ series, shards, churn int }

func (d dataset) write(w io.Writer, shard int, elapsed time.Duration) error {
	// Spread replacements evenly across shards, cycling through slots in order.
	replaced := int64(elapsed.Seconds() * float64(d.series) * float64(d.churn) / 360000)
	out := bufio.NewWriterSize(w, 65536)
	for i := shard; i < d.series; i += d.shards {
		generation := (replaced + int64(d.series-1-i)) / int64(d.series)
		x := (uint64(i) + 42) * 11400714819323198485
		if _, err := fmt.Fprintf(out, "lab_value{slot=\"%d\",generation=\"%d\",region=\"%d\",zone=\"%d\",service=\"%d\",tenant=\"%d\",method=\"%d\",status=\"%d\"} %d\n", i, generation, x>>61, (x>>56)%3, (x>>40)%100, (x>>20)%1000, (x>>16)%4, (x>>8)%5, (int64(x%1000)+int64(elapsed.Seconds()))%1000); err != nil {
			return err
		}
	}
	return out.Flush()
}

func main() {
	var d dataset
	flag.IntVar(&d.series, "series", 100000, "active series")
	flag.IntVar(&d.shards, "shards", 100, "scrape paths")
	flag.IntVar(&d.churn, "churn", 0, "percent replaced per hour")
	flag.Parse()
	if d.series < 1 || d.series > 20000000 || d.shards < 1 || d.shards > d.series || d.churn < 0 || d.churn > 500 {
		log.Fatal("require 1 <= shards <= series <= 20000000 and churn in [0,500]")
	}
	start := time.Now()
	http.HandleFunc("GET /metrics/{shard}", func(w http.ResponseWriter, r *http.Request) {
		n, err := strconv.Atoi(r.PathValue("shard"))
		if err != nil || n < 0 || n >= d.shards {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		if err := d.write(w, n, time.Since(start)); err != nil {
			log.Print(err)
		}
	})
	log.Fatal(http.ListenAndServe(":8080", nil))
}
