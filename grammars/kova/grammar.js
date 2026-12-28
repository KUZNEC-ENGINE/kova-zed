// Kova 0.3.2 structural highlighting grammar. 
// This intentionally accepts incomplete source while editing.
const keywords = [
  'let','var','const','implements','extends','import',
  'pub','export','packed','indirect','unsafe','if','else','match','for','in',
  'break','continue','return','try','lock','as','become','unreachable','mut','own',
  'panic','debug_print','taskgroup','spawn','hold','yield','type'
];
module.exports = grammar({
  name: 'kova',
  extras: $ => [/[ \t\r\n]+/, $.comment],
  word: $ => $.identifier,
  rules: {
    source_file: $ => repeat(choice($.function_definition, $.struct_definition, $.enum_definition, $.interface_definition, $.test_definition, $._item)),
    _item: $ => choice($.keyword, $.boolean, $.null, $.builtin_type, $.identifier,
      $.number, $.duration, $.string, $.raw_string, $.multiline_string, $.raw_multiline_string,
      $.character, $.block, $.parenthesized, $.bracketed, $.operator, $.delimiter),
    
    function_definition: $ => prec.right(seq(choice('fn','iterator'), optional(field('receiver', $.receiver)), optional(seq(field('owner', $.identifier), '.')), optional(choice('->','.')), field('name', $.identifier), optional($.generic_parameters), field('parameters', $.parameters), optional(field('return_type', $.type_expression)), optional(seq('in', $.identifier)), optional(field('body', $.block)))),
    receiver: $ => seq('(', field('name', $.identifier), ':', field('type', $.type_expression), ')'),
    parameters: $ => seq('(', optional(seq($.parameter, repeat(seq(',', $.parameter)), optional(','))), ')'),
    parameter: $ => seq(field('name', $.identifier), ':', field('type', $.type_expression)),
    generic_parameters: $ => seq('<', repeat1(choice($.identifier, $.builtin_type, ',', ':', '::', '.', $.type_arguments)), '>'),
    type_expression: $ => prec.right(seq(repeat(choice('mut','own','?','!', $.bracketed)), choice($.identifier, $.builtin_type, $.function_type), repeat(choice(seq(choice('::','.'),choice($.identifier,$.builtin_type)), $.type_arguments)), optional(seq('!', $.type_expression)))),
    function_type: $ => prec.right(seq('fn', '(', optional(seq($.type_expression, repeat(seq(',', $.type_expression)), optional(','))), ')', optional($.type_expression))),
    type_arguments: $ => seq('<', $.type_expression, repeat(seq(',', $.type_expression)), optional(','), '>'),
    _header_item: $ => prec(-1, choice($.identifier, $.builtin_type, $.number, $.generic_parameters, $.bracketed, $.parenthesized, '::', '.', '?', '!', 'mut','own','in',',','->','implements','extends')),
    struct_definition: $ => seq('struct', field('name', $.identifier), optional($.generic_parameters), optional(seq('implements', $.type_expression, repeat(seq(',', $.type_expression)))), field('body', $.struct_body)),
    struct_body: $ => seq('{', repeat(choice($.field_definition, $.delimiter)), '}'),
    field_definition: $ => prec.right(seq(optional('pub'), field('name', $.identifier), ':', field('type', $.type_expression), optional(seq('=', repeat1($._field_value))))),
    _field_value: $ => choice($.keyword, $.boolean, $.null, $.builtin_type, $.identifier, $.number, $.duration, $.string, $.raw_string, $.multiline_string, $.raw_multiline_string, $.character, $.block, $.parenthesized, $.bracketed, $.operator, ':'),
    enum_definition: $ => seq('enum', field('name', $.identifier), optional($.generic_parameters), optional(seq('implements', $.type_expression, repeat(seq(',', $.type_expression)))), field('body', $.block)),
    interface_definition: $ => seq('interface', field('name', $.identifier), optional($.generic_parameters), optional(seq('extends', $.type_expression, repeat(seq(',', $.type_expression)))), field('body', $.interface_body)),
    interface_body: $ => seq('{', repeat(choice($.function_definition,$._item)), '}'),
    test_definition: $ => seq('test', field('name', $.string), optional($.parameters), optional(seq('panics',$.string)), field('body', $.block)),
    keyword: $ => choice(...keywords),

    boolean: $ => choice('true','false'),
    null: $ => 'null',
    builtin_type: $ => choice('i8','i16','i32','i64','isize','u8','u16','u32','u64','usize',
      'f32','f64','bool','String','List','Map','Set','Ptr','AnyPtr','Self'),
    identifier: $ => /[a-zA-Z_][a-zA-Z0-9_]*/,
    comment: $ => token(seq('//', /[^\r\n]*/)),
    number: $ => token(choice(/0[xX][0-9a-fA-F_]+/, /0[bB][01_]+/, /0[oO][0-7_]+/,
       /[0-9][0-9_]*(\.[0-9][0-9_]*)?([eE][+-]?[0-9][0-9_]*)?/)),
    duration: $ => token(/[0-9][0-9_]*(ns|us|ms|min|s|h)/),
    string: $ => seq('"', repeat(choice($.escape_sequence, $.interpolation, $.string_text)), '"'),
    string_text: $ => token.immediate(choice(/[^"\\$\r\n]+/, /\$[^{]/, '$')),
    escape_sequence: $ => token.immediate(/\\(u\{[0-9a-fA-F]+\}|x[0-9a-fA-F]{2}|\$\{|[^\r\n])/),
    interpolation: $ => seq(token.immediate('${'), repeat($._item), '}'),
    raw_string: $ => token(choice(/r"[^"\r\n]*"/, /r#"([^#]|#([^"\r\n]|"[^#]))*"#/, /r##"([^"]|"[^#]|"#[^#])*"##/)),
    multiline_string: $ => token(seq('"""', repeat(choice(/[^"\\]+/, /"[^"]/, /""[^"]/, /\\./)), '"""')),
    raw_multiline_string: $ => token(seq('r"""', repeat(choice(/[^"]+/, /"[^"]/, /""[^"]/)), '"""')),
    character: $ => token(/'([^'\\\r\n]|\\(x[0-9a-fA-F]{2}|[^'\r\n])|\\')'/),
    block: $ => seq('{', repeat(choice($._item, $.nested_fn)), '}'),
    nested_fn: $ => 'fn',
    parenthesized: $ => seq('(', repeat($._item), ')'),
    bracketed: $ => seq('[', repeat($._item), ']'),
    operator: $ => choice('->','=>','::','..<','..=','..','??','==','!=','<=','>=','<<=','>>=','<<','>>',
      '&&','||','+%=','-%=','*%=','+%','-%','*%','+=','-=','*=','/=','%=','&=','|=','^=',
      '+','-','*','/','%','<','>','=','!','?','&','|','^','~','.'),
    delimiter: $ => choice(':',',',';','@','#'),
  }
});




