import { type Home as HomeData, type useApi } from "../api";
import CoinFlip from "../sections/CoinFlip";
import Hero from "../sections/Hero";
import Lookup from "../sections/Lookup";
import Market from "../sections/Market";
import Questions from "../sections/Questions";
import ReadOnly from "../sections/ReadOnly";
import Tape from "../sections/Tape";

export default function Home({ of }: { of: ReturnType<typeof useApi<HomeData>> }) {
  const home = of.data;
  return (
    <>
      <Hero home={home} />
      <Market home={home} error={of.error} retry={of.retry} />
      <CoinFlip />
      <Questions home={home} />
      <Tape home={home} />
      <ReadOnly />
      <Lookup />
    </>
  );
}
