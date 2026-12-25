import React from 'react';
import {Redirect} from '@docusaurus/router';
import useBaseUrl from '@docusaurus/useBaseUrl';

// The Introduction page was replaced by the Quickstart. Old links land here.
export default function IntroRedirect() {
  return <Redirect to={useBaseUrl('/docs/quickstart')} />;
}
