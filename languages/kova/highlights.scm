(comment) @comment
(keyword) @keyword
(boolean) @boolean
(null) @constant.builtin
(builtin_type) @type.builtin
(number) @number
(duration) @number
(string) @string
(raw_string) @string
(multiline_string) @string
(raw_multiline_string) @string
(character) @string
(escape_sequence) @string.escape
(interpolation "${" @punctuation.special "}" @punctuation.special)
(operator) @operator
(delimiter) @punctuation.delimiter
["(" ")" "[" "]" "{" "}"] @punctuation.bracket

((identifier) @constant
 (#match? @constant "^[A-Z][A-Z0-9_]*([A-Z][A-Z0-9_]*|_[A-Z0-9_]*)$"))
((identifier) @type
 (#match? @type "^[A-Z]([a-z][a-zA-Z0-9]*)?$"))
((identifier) @function
 . (parenthesized))
((keyword) @_def
 . (identifier) @function
 (#eq? @_def "fn"))
((keyword) @_binding
 . (identifier) @variable
 (#any-of? @_binding "let" "var"))


["fn" "iterator" "struct" "enum" "interface" "test" "implements" "extends" "pub" "mut" "own" "panics"] @keyword
(function_definition name: (identifier) @function)
(struct_definition name: (identifier) @type)
(enum_definition name: (identifier) @type)
(interface_definition name: (identifier) @type)
(field_definition name: (identifier) @property)
(parameter name: (identifier) @variable.parameter)
(receiver name: (identifier) @variable.parameter)
