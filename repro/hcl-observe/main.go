// Evaluate attributes from the actual HCL file using HashiCorp's expression evaluator.
package main

import (
	"encoding/json"
	"io"
	"os"
	"time"

	"github.com/hashicorp/hcl/v2/hclparse"
	"github.com/hashicorp/hcl/v2/hclsyntax"
)

func main() {
	source, err := io.ReadAll(os.Stdin)
	if err != nil {
		panic(err)
	}
	file, diags := hclparse.NewParser().ParseHCL(source, "input.hcl")
	if diags.HasErrors() {
		panic(diags.Error())
	}
	attrs := file.Body.(*hclsyntax.Body).Attributes
	keys := os.Args[1:]
	timed := len(keys) > 0 && keys[0] == "--timed"
	if timed {
		keys = keys[1:]
	}
	evaluate := func() []any {
		values := make([]any, 0)
		for _, key := range keys {
			if attr, ok := attrs[key]; ok {
				value, diags := attr.Expr.Value(nil)
				if diags.HasErrors() {
					panic(diags.Error())
				}
				n, accuracy := value.AsBigFloat().Int64()
				if accuracy != 0 {
					panic("expected an exact integer")
				}
				values = append(values, n)
			} else {
				values = append(values, nil)
			}
		}
		return values
	}
	var output any
	if timed {
		samples := make([]any, 0, 6)
		for i := 0; i < 6; i++ {
			start := time.Now()
			values := evaluate()
			samples = append(samples, []any{time.Since(start).Nanoseconds(), values})
		}
		output = samples
	} else {
		output = evaluate()
	}
	if err := json.NewEncoder(os.Stdout).Encode(output); err != nil {
		panic(err)
	}
}
