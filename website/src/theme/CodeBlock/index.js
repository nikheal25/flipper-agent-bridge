import React from 'react';
import CodeBlock from '@theme-original/CodeBlock';

// Every code box gets the same header bar. A block names its own with title="..."; the others get the name of
// their language, so a command, a file and an output all look alike.
const labels = {
  sh: 'Terminal',
  bash: 'Terminal',
  shell: 'Terminal',
  zsh: 'Terminal',
  json: 'JSON',
  toml: 'TOML',
  yaml: 'YAML',
  python: 'Python',
  py: 'Python',
  c: 'C',
  js: 'JavaScript',
  text: 'Text',
};

export default function CodeBlockWithHeader(props) {
  const language = props.language ?? /language-([\w-]+)/.exec(props.className ?? '')?.[1];
  return <CodeBlock {...props} title={props.title ?? labels[language]} />;
}
