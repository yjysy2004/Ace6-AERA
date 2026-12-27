#include "aeraui/display_transform.hpp"
#include "aeraui/runner.hpp"
#include <cassert>

int main() {
  constexpr auto metrics = aeraui::DisplayMetrics::FromThemeMetrics(
      true, 2377, 120, 50, 30, 1080);
  static_assert(metrics.adaptive_resolution);
  static_assert(metrics.logical_width == 1440);
  static_assert(metrics.logical_height == 3169);
  static_assert(metrics.status_bar_height == 120);

  constexpr auto portrait = aeraui::DisplayTransform::Adaptive(1272, 2800, 3169, 1440);
  static_assert(portrait.IsValid() && portrait.IsScaled());
  assert(portrait.ToLogicalX(0) == 0);
  assert(portrait.ToLogicalX(1271) == 1439);
  assert(portrait.ToLogicalY(0) == 0);
  assert(portrait.ToLogicalY(2799) == 3168);

  constexpr auto landscape = aeraui::DisplayTransform::Adaptive(2800, 1272, 1440, 3169);
  static_assert(landscape.IsValid() && landscape.IsScaled());
  assert(landscape.ToLogicalX(0) == 0);
  assert(landscape.ToLogicalX(2799) == 3168);
  assert(landscape.ToLogicalY(0) == 0);
  assert(landscape.ToLogicalY(1271) == 1439);

  int last_x = -1;
  for (int x = 0; x < 1272; ++x) {
    const int mapped = portrait.ToLogicalX(x);
    assert(mapped >= last_x && mapped >= 0 && mapped < 1440);
    last_x = mapped;
  }
  assert(last_x == 1439);
  return 0;
}
