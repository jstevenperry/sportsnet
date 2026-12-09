/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.config;

import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import org.springframework.stereotype.Component;

@Component("nflNetworkUtils")
public class NflNetworkUtils extends AbstractNetworkUtils {

    public static final String NETWORK_TYPE = "NFL";

}
