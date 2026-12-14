package com.jstevenperry.sportsnet.nba.config;

import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import org.springframework.stereotype.Component;

@Component("nbaNetworkUtils")
public class NbaNetworkUtils extends AbstractNetworkUtils {

    public static final String NETWORK_TYPE = "NBA";

}
