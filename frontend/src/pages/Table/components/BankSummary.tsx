import type { FC } from 'react';

import type { Bank, HouseRules } from '../../../types/game';
import { formatEuro } from '../utils';

interface BankSummaryProperties {
  bank: Bank;
  rules: HouseRules;
}

const BankSummary: FC<BankSummaryProperties> = ({ bank, rules }) => (
  <section className="rounded-md border border-dashed border-stone-300 p-3 text-stone-700">
    <div className="text-base font-semibold">Bank</div>
    <div>
      houses left {bank.houses}/{rules.bankHouses}
    </div>
    <div>
      hotels left {bank.hotels}/{rules.bankHotels}
    </div>
    {rules.freeParkingPot && <div>Free Parking pot {formatEuro(bank.freeParkingPot)}</div>}
  </section>
);

export default BankSummary;
