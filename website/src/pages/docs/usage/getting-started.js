import React from 'react';
import {Redirect} from '@docusaurus/router';
import useBaseUrl from '@docusaurus/useBaseUrl';

// The Install page moved to /docs/usage/install. Old links land here.
export default function GettingStartedRedirect() {
  return <Redirect to={useBaseUrl('/docs/usage/install')} />;
}
