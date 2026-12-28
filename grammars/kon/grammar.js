module.exports = grammar({
 name: 'kon',
 extras: $ => [/\s/, $.comment],
 word: $ => $.identifier,
 rules: {
  document: $ => $._value,
  _value: $ => choice($.object, $.array, $.tuple, $.symbol, $.string, $.number, $.boolean, $.null),
  object: $ => seq(optional(field('tag', $.tag)), '{', optional(seq($.field, repeat(seq(',', $.field)), optional(','))), '}'),
  field: $ => seq(field('name', $.identifier), ':', field('value', $._value)),
  array: $ => seq('[', optional(seq($._value, repeat(seq(',', $._value)), optional(','))), ']'),
  tuple: $ => seq(field('tag', $.tag), '(', optional(seq($._value, repeat(seq(',', $._value)), optional(','))), ')'),
  symbol: $ => $.tag,
  tag: $ => seq($.identifier, repeat(seq('.', $.identifier))),
  identifier: $ => /[a-zA-Z_][a-zA-Z0-9_]*/,
  string: $ => seq('"', repeat(choice($.string_content, $.escape_sequence)), '"'),
  string_content: $ => token.immediate(/[^"\\\x00-\x1f]+/),
  escape_sequence: $ => token.immediate(/\\["\\nrt0]/),
  number: $ => /-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?/,
  boolean: $ => choice('true','false'),
  null: $ => 'null',
  comment: $ => token(seq('//', /[^\r\n]*/))
 }
});