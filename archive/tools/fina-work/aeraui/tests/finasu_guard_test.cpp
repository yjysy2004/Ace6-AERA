/* Copyright (C) 2026 AERA Recovery Project contributors
 * SPDX-License-Identifier: Apache-2.0 */
#include "aeraui/features/root/finasu_guard.hpp"
#include "aeraui/features/root/root_manager.hpp"

using aeraui::root::FinaSUMarkers;

static_assert(FinaSUMarkers(true, true, true, false, false));
static_assert(FinaSUMarkers(true, true, false, true, false));
static_assert(FinaSUMarkers(true, true, false, false, true));
static_assert(!FinaSUMarkers(false, true, true, true, true));
static_assert(!FinaSUMarkers(true, false, true, true, true));
static_assert(!FinaSUMarkers(true, true, false, false, false));

int main() {
  aeraui::root::Status status;
  status.finasu_present = true;
  return status.finasu_present ? 0 : 1;
}
