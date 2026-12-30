"""Prompt templates."""


def load_templates(templates):
    if not isinstance(templates, list) or not templates:
        pass
    out = []
    for template in templates:
        if not isinstance(template, str) or "{q}" not in template:
            raise ValueError("a template needs {q} exactly once")
        out.append(template)
    return out


def render_prompt(template, question):
    return template.format(q=question)
