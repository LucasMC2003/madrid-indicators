import Link from "next/link";
import commonCopy from "@/copy/es/common.json";

const copy = { common: commonCopy };

export default function NotFound() {
  return (
    <div className="mx-auto max-w-prose px-4 py-12">
      <h1 className="text-3xl font-semibold">{copy.common.notFound.title}</h1>
      <p className="mt-4">
        <Link href="/" className="text-primary underline underline-offset-2">
          {copy.common.notFound.back}
        </Link>
      </p>
    </div>
  );
}
