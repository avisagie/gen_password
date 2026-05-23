package main

import (
	"bufio"
	"bytes"
	"crypto/rand"
	_ "embed"
	"flag"
	"fmt"
	"math"
	"math/big"
)

//go:embed words.txt
var wordData []byte

const (
	consonantsLower = "cdfghjklmnpqrstvwxyz"
	consonants      = "CDFGHJKLMNPQRSTVWXYZ" + consonantsLower
	vowelsLower     = "aeiouy"
	numbers         = "1234567890"
	symbols         = "!$%^&*-"
)

func pick(options string) (byte, float64) {
	n, err := rand.Int(rand.Reader, big.NewInt(int64(len(options))))
	if err != nil {
		panic(err)
	}
	return options[n.Int64()], math.Log2(float64(len(options)))
}

func pickFrom(slice []string) (string, float64) {
	n, err := rand.Int(rand.Reader, big.NewInt(int64(len(slice))))
	if err != nil {
		panic(err)
	}
	return slice[n.Int64()], math.Log2(float64(len(slice)))
}

func capitalize(s string) string {
	if s == "" || s[0] < 'a' || s[0] > 'z' {
		return s
	}
	return string(s[0]-32) + s[1:]
}

func genSyllables(nsyllables, nsymbols, nnumbers int) (string, float64) {
	var pwd []byte
	var bits float64

	for range nsyllables {
		c, b := pick(consonants)
		pwd = append(pwd, c)
		bits += b

		v, b := pick(vowelsLower)
		pwd = append(pwd, v)
		bits += b

		cv, b := pick(vowelsLower + consonantsLower)
		pwd = append(pwd, cv)
		bits += b
	}
	for range nsymbols {
		s, b := pick(symbols)
		pwd = append(pwd, s)
		bits += b
	}
	for range nnumbers {
		d, b := pick(numbers)
		pwd = append(pwd, d)
		bits += b
	}

	return string(pwd), bits
}

func shuffle(parts []string) float64 {
	n := len(parts)
	for i := n - 1; i > 0; i-- {
		j, err := rand.Int(rand.Reader, big.NewInt(int64(i+1)))
		if err != nil {
			panic(err)
		}
		parts[i], parts[j.Int64()] = parts[j.Int64()], parts[i]
	}
	return math.Log2(float64(factorial(n)))
}

func factorial(n int) int {
	r := 1
	for i := 2; i <= n; i++ {
		r *= i
	}
	return r
}

func genWords(nwords, nsymbols, nnumbers int) (string, float64) {
	var words []string
	sc := bufio.NewScanner(bytes.NewReader(wordData))
	for sc.Scan() {
		if w := sc.Text(); w != "" {
			words = append(words, w)
		}
	}

	var parts []string
	var bits float64

	for range nwords {
		w, b := pickFrom(words)
		parts = append(parts, capitalize(w))
		bits += b
	}

	// build digit block
	digits := ""
	for range nnumbers {
		d, b := pick(numbers)
		digits += string(d)
		bits += b
	}
	parts = append(parts, digits)

	for range nsymbols {
		s, b := pick(symbols)
		parts = append(parts, string(s))
		bits += b
	}

	bits += shuffle(parts)

	pwd := ""
	for _, p := range parts {
		pwd += p
	}
	return pwd, bits
}

func main() {
	useWords := flag.Bool("words", false, "use word list instead of syllables")
	flag.Parse()

	var p string
	var bits float64

	if *useWords {
		p, bits = genWords(4, 1, 3)
	} else {
		p, bits = genSyllables(3, 1, 5)
	}

	fmt.Println(p)
	fmt.Printf("-> %.1f bits\n", bits)
}
