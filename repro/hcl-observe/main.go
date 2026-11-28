// Evaluate attributes from the actual HCL file using HashiCorp's expression evaluator.
package main

import (
    "encoding/json"
    "io"
    "os"

    "github.com/hashicorp/hcl/v2/hclparse"
    "github.com/hashicorp/hcl/v2/hclsyntax"
)

func main() {
    source, err := io.ReadAll(os.Stdin)
    if err != nil { panic(err) }
    file, diags := hclparse.NewParser().ParseHCL(source, "input.hcl")
    if diags.HasErrors() { panic(diags.Error()) }
    attrs := file.Body.(*hclsyntax.Body).Attributes
    values := make([]any, 0)
    for _, key := range os.Args[1:] {
        if attr, ok := attrs[key]; ok {
            value, diags := attr.Expr.Value(nil)
            if diags.HasErrors() { panic(diags.Error()) }
            n, accuracy := value.AsBigFloat().Int64()
            if accuracy != 0 { panic("expected an exact integer") }
            values = append(values, n)
        } else {
            values = append(values, nil)
        }
    }
    if err := json.NewEncoder(os.Stdout).Encode(values); err != nil { panic(err) }
}
