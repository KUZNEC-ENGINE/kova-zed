(function_definition body: (block) @function.inside) @function.around
(struct_definition body: (struct_body) @class.inside) @class.around
(enum_definition body: (block) @class.inside) @class.around
(interface_definition body: (interface_body) @class.inside) @class.around
(test_definition body: (block) @function.inside) @function.around
(comment)+ @comment.around
