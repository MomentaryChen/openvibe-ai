import { Suspense, type ReactNode } from "react";

type PageSuspenseProps = {
  children: ReactNode;
};

/** Wraps client pages that call `useSearchParams` for Next.js static generation. */
export function PageSuspense({ children }: PageSuspenseProps): JSX.Element {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-[40vh] items-center justify-center p-8 text-admin-muted">
          載入中…
        </div>
      }
    >
      {children}
    </Suspense>
  );
}
