import { type AppType } from "next/dist/shared/lib/utils";
import { Geist } from "next/font/google";
import { useEffect } from "react";
import * as Sentry from "@sentry/browser";

import "~/styles/globals.css";

const geist = Geist({
  subsets: ["latin"],
});

const SENTRY_DSN = process.env.NEXT_PUBLIC_SENTRY_DSN;

const MyApp: AppType = ({ Component, pageProps }) => {
  useEffect(() => {
    if (SENTRY_DSN && !Sentry.isInitialized()) {
      Sentry.init({
        dsn: SENTRY_DSN,
        tracesSampleRate: 0.1,
      });
    }
  }, []);

  return (
    <div className={geist.className}>
      <Component {...pageProps} />
    </div>
  );
};

export default MyApp;
